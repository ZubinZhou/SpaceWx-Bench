"""A standalone HTML summary. All user-supplied fields are escaped."""
from html import escape
from fractions import Fraction


def fmt(x):
    return f'{x:+.7g}'


def render(r):
    h=lambda x:escape(str(x),quote=True)
    decision='Pass' if r['passed'] else 'Fail'
    color='#146453' if r['passed'] else '#913522'
    scope={'pass':'Per-lead minima already certify a pass.',
           'fail':'Replaying the additive mask already certifies a failure.',
           'open':'These two shortcuts leave the decision open.'}[r['screen']]
    def card(name,val):
        return f'<div>{name}<strong>{val}</strong></div>'
    summary=''.join([card('Scheduled',r['scheduled']),card('Verified',r['verified']),
                     card('Normal gain',fmt(r['nominal'])),card('Worst gain',fmt(r['minimum']))])
    rows=''.join('<tr><th>'+h(row['lead'])+'</th><td>'+str(row['verified'])+' / '+str(row['scheduled'])+
                 '</td>'+''.join('<td>'+fmt(row[k])+'</td>' for k in ('reference','candidate','gain','under_shared_loss'))+
                 '</tr>' for row in r['by_lead'])
    bounds=''.join(card(k,fmt(r[field])) for k,field in [('Separate minima','separate'),
                    ('Single losses added','additive'),('That mask replayed','replay_additive')])
    limits=[]
    for b,item in r['nominal_uncertainty'].items():
        val=item['interval']
        limits.append(str(b)+' days, '+str(item['blocks'])+' blocks · '+
                      ('insufficient support' if val is None else ' to '.join(map(fmt,val))))
    witness=', '.join(h(v) for v in r['lost']) or 'None required'
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Forecast audit | {decision}</title>
<style>body{{background:#f5f5ef;color:#142e3e;font:16px/1.54 system-ui;margin:4% auto;padding:0 5%;max-width:930px}}
h1{{font-size:clamp(29px,4vw,44px);line-height:1.1;color:{color}}}
section{{background:white;padding:1em 1.3em;border-top:3px solid #285975;overflow:auto;margin:1.15em 0}}
aside{{display:flex;flex-wrap:wrap;gap:1em 2em}}strong{{display:block;font-size:1.36em}}
h2{{font-size:1.2em;margin:.3em 0 .7em}}table{{border-collapse:collapse;width:100%}}
td,th{{padding:.6em;text-align:right;border-bottom:1px solid #d4dadd;font-variant-numeric:tabular-nums}}
th:first-child{{text-align:left}}code{{overflow-wrap:anywhere}}small{{color:#425668}}</style>
<header>FORECAST AUDIT &nbsp; / &nbsp; {h(r['loss'].upper())} · {h(r['averaging'])}
<h1>{decision} at a margin of {float(Fraction(r['threshold'])):.7g}</h1>
Reference loss minus candidate loss must exceed the margin. Decisions use the exact scaled ratio before display rounding.</header>
<section><aside>{summary}</aside><p>At most {r['cap']} of {r['versions']} versions missing in at most {r['segments']} runs.
{r['no_version']} scheduled decisions have no eligible version.</p>
<h2>One worst case · {r['used_segments']} runs</h2><code>{witness}</code>
<p>Each missing version is removed from every use. Runs follow the eligible list. They need not be continuous in time.</p></section>
<section><h2>One common loss of reports</h2><table><thead><tr><th>Lead</th><th>Scored</th><th>Reference loss</th>
<th>Candidate loss</th><th>Gain</th><th>Gain under this mask</th></tr></thead><tbody>{rows}</tbody></table></section>
<section><h2>{scope}</h2><aside>{bounds}</aside><p>Separate minima are a lower bound. The additive estimate ignores interactions.
Its actual replay gives an upper bound. The full calculation uses {h(r['solver'])}.</p></section>
<section><h2>Normal gain only · 95% paired block intervals</h2>{'<br>'.join(limits)}
<p>These are descriptive, pointwise intervals. They do not cover the worst case. Fixed records and availability assumptions
cannot estimate real failure probabilities or future performance. Inspect missing outcomes and clock provenance.</p></section>
<small>Schedule and options SHA-256<br><code>{h(r['forecast_sha256'])}</code><br>
Outcomes SHA-256<br><code>{h(r['truth_sha256'])}</code></small></html>"""
