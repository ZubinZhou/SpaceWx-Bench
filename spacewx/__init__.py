"""Local forecasts on the pinned SpaceWx-Bench calendars. Public API."""

from .core import TASKS, baseline, evaluate, export, load_dataset, predict, prepare


def sample(task):
    """Tiny artificial D1–D3 arrays for testing code. They cannot be scored."""
    from .practice import artificial

    return artificial(task.upper())


def load_split(task, calendar=None, *, fold=None):
    """Load one development fold. Specify the fold when there are several."""
    return load_dataset(task, calendar).split(fold)
