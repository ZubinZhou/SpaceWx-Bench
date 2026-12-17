"""Matched temporal, recurrent, MLP and tree models. See PLAN.md."""
import ctypes
import numpy as np
from storm import require, array_id

WIDTH = 32


def neural(device, bus, arch):
    import torch
    from torch import nn
    from torch.nn import functional as F

    if bus:
        buf = ctypes.create_string_buffer(32)
        require(device == 'cuda' and torch.cuda.device_count() == 1
                and ctypes.CDLL('libamdhip64.so').hipDeviceGetPCIBusId(buf, 32, 0) == 0
                and buf.value.decode().lower() == bus.lower(), 'physical GPU')
        print('checked', bus, torch.cuda.mem_get_info(), flush=True)
    torch.set_num_threads(1)

    class Block(nn.Module):
        def __init__(self, dilation):
            super().__init__()
            self.lag = dilation
            self.norm = nn.LayerNorm(WIDTH)
            self.map = nn.Linear(3*WIDTH, WIDTH)

        def forward(self, x):
            z = self.norm(x)
            earlier = [F.pad(z[:, :-k], (0, 0, k, 0)) for k in (2*self.lag, self.lag)]
            return x + F.gelu(self.map(torch.cat(earlier + [z], -1)))

    class TCN(nn.Module):
        def __init__(self):
            super().__init__()
            self.embed = nn.Linear(15, WIDTH)
            self.blocks = nn.Sequential(*(Block(k) for k in (1, 2, 4, 8, 16, 32)))
            self.norm = nn.LayerNorm(WIDTH)
            self.head = nn.Linear(WIDTH+4, 5)

        def forward(self, seq, state):
            val = self.blocks(self.embed(F.pad(seq, (0, 0, 24, 0))))[:, -1]
            return self.head(torch.cat((self.norm(val), state), 1))

    class Recurrent(nn.Module):
        def __init__(self):
            super().__init__()
            self.encoder=nn.GRU(15,64,batch_first=True)
            self.head=nn.Linear(68,5)
        def forward(self,seq,state):
            _,h=self.encoder(seq)
            return self.head(torch.cat([h[-1],state],1))

    class Joint(nn.Module):
        def __init__(self):
            super().__init__()
            self.layers=nn.Sequential(nn.Linear(724,64),nn.GELU(),nn.Linear(64,32),nn.GELU(),nn.Linear(32,5))
        def forward(self,seq,state):
            return self.layers(torch.cat([seq.flatten(1),state],1))

    def fit(train, y, test, seed):
        rng = np.random.default_rng(seed)
        torch.manual_seed(seed)
        net = {'TCN':TCN,'GRU':Recurrent,'MLP':Joint}[arch]().to(device)
        initial=array_id(torch.cat([p.detach().flatten() for p in net.parameters()]).cpu().numpy())
        batch = 1024
        x, s = [torch.as_tensor(v, device=device) for v in train]
        labels = torch.as_tensor(y, device=device, dtype=torch.float32)
        tx, ts = [torch.as_tensor(v, device=device) for v in test]
        optimizer = torch.optim.AdamW(net.parameters(), lr=.001, weight_decay=.01, foreach=True)
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, 11, eta_min=.00005)
        stats, orders = [], []
        for epoch in range(12):
            net.train()
            order = rng.permutation(len(labels))
            orders.append(array_id(order))
            total = labels.new_zeros(())
            for idx in torch.as_tensor(order, device=device).split(batch):
                optimizer.zero_grad(set_to_none=True)
                output = net(x[idx], s[idx])
                truth = labels[idx]
                loss = F.mse_loss(output[:, :2], truth[:, :2])
                loss = loss + F.binary_cross_entropy_with_logits(output[:, 2:], truth[:, 2:])
                loss.backward()
                nn.utils.clip_grad_norm_(net.parameters(), 1., error_if_nonfinite=True)
                optimizer.step()
                total += loss.detach()*len(idx)
            stats.append(float(total/len(labels)))
            require(np.isfinite(stats[-1]), 'loss')
            if epoch < 11:
                sched.step()
        net.eval()
        with torch.no_grad():
            preds = torch.cat([net(a, b)[:, 2:].sigmoid()
                               for a, b in zip(tx.split(batch), ts.split(batch))])
            arr = preds.cpu().numpy().astype('f8')
            state = {k: v.detach().cpu().numpy() for k, v in net.state_dict().items()}
        return arr, state, dict(initial=initial,torch=str(torch.__version__), hip=torch.version.hip,
                                parameters=sum(z.numel() for z in net.parameters()),
                                device=device, bus=bus, losses=stats, orders=orders,
                                steps=12*((len(y)+batch-1)//batch))
    return fit


def tabular(train, y, test, seed):
    import sklearn
    from sklearn.ensemble import HistGradientBoostingClassifier
    def flat(pair):
        x, state = pair
        return np.column_stack((x.reshape(len(x), -1), state))
    x, tx = flat(train), flat(test)
    outputs = []
    for yy in y[:, 2:].T:
        est = HistGradientBoostingClassifier(max_iter=100, learning_rate=.08, max_leaf_nodes=15,
                 l2_regularization=1., early_stopping=False, random_state=seed)
        est.fit(x, yy)
        outputs.append(est.predict_proba(tx)[:, 1])
    return np.column_stack(outputs), {}, dict(sklearn=sklearn.__version__, steps=300)



