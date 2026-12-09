"""Statistical diagnostics for already computed, aligned OOS observations."""

from itertools import combinations
from math import comb, e, isfinite, log, sqrt
from random import Random
from statistics import NormalDist, mean, median, stdev

from .metrics import finite_number

NORMAL = NormalDist()
NOT_COMPUTABLE = "NOT COMPUTABLE"


def finite_series(values):
    values = list(values)
    if any(not finite_number(v) for v in values):
        raise ValueError("observations must be finite")
    return values


def block_ci(values, *, block, draws=2000, seed=0):
    """Circular moving-block percentile interval for the mean."""
    values = finite_series(values)
    n = len(values)
    if type(block) is not int or type(draws) is not int or block < 1 or draws < 100:
        raise ValueError("invalid bootstrap configuration")
    if n < max(10, 3 * block):
        return NOT_COMPUTABLE
    rng = Random(seed)
    means = []
    for _ in range(draws):
        sample = []
        while len(sample) < n:
            start = rng.randrange(n)
            sample.extend(values[(start + i) % n] for i in range(block))
        means.append(mean(sample[:n]))
    means.sort()
    return means[int(.025 * (draws - 1))], means[int(.975 * (draws - 1))]


def cost_stress(trades):
    """Static replay accounting with frozen fills and sizes."""
    trades = list(trades)
    required = ("net", "spread", "slippage", "commission")
    if not trades or any(not finite_number(t.get(k)) for t in trades for k in required):
        return NOT_COMPUTABLE
    result = {str(factor): mean(t["net"] - (factor - 1) *
                             (t["spread"] + t["slippage"] + t["commission"]) for t in trades)
            for factor in (1.0, 1.5, 2.0)}
    return result if all(map(isfinite, result.values())) else NOT_COMPUTABLE


def paired_deltas(reference, variants):
    """Use the same ordered evaluation units for sensitivity and ablation."""
    reference = finite_series(reference)
    results = {}
    for name, series in sorted(variants.items()):
        series = finite_series(series)
        if len(series) != len(reference):
            raise ValueError("variants must be paired with the baseline")
        results[name] = mean(b - a for a, b in zip(reference, series)) if series else NOT_COMPUTABLE
    return results


def deflated_sharpe(returns, trial_sharpes, *, effective_trials, trial_periods_per_year=None):
    """Bailey–López de Prado PSR versus the expected maximum null Sharpe."""
    returns, trials = finite_series(returns), finite_series(trial_sharpes)
    if type(effective_trials) is not int or not 2 <= effective_trials <= len(trials):
        return NOT_COMPUTABLE
    if len(returns) < 30 or len(trials) < 5 or trial_periods_per_year is None:
        return NOT_COMPUTABLE
    if not finite_number(trial_periods_per_year) or trial_periods_per_year < 1:
        raise ValueError("invalid trial Sharpe annualization basis")
    trials = [sr / sqrt(trial_periods_per_year) for sr in trials]
    dispersion = stdev(trials)
    scale = max(map(abs, returns))
    if not scale or not dispersion or not isfinite(dispersion):
        return NOT_COMPUTABLE
    returns = [r / scale for r in returns]
    center = mean(returns)
    sigma = sqrt(mean((r - center) ** 2 for r in returns))
    if sigma == 0:
        return NOT_COMPUTABLE
    sr = center / stdev(returns)
    skew = mean(((r - center) / sigma) ** 3 for r in returns)
    kurtosis = mean(((r - center) / sigma) ** 4 for r in returns)
    gamma = .5772156649015329
    n = effective_trials
    benchmark = dispersion * ((1 - gamma) * NORMAL.inv_cdf(1 - 1 / n)
                                + gamma * NORMAL.inv_cdf(1 - 1 / (n * e)))
    adjustment = 1 - skew * sr + (kurtosis - 1) * sr ** 2 / 4
    return NORMAL.cdf((sr - benchmark) * sqrt((len(returns) - 1) / adjustment)) if adjustment > 0 else NOT_COMPUTABLE


def pbo(matrix, *, blocks=8):
    """CSCV using mean return as the declared selection objective."""
    names = sorted(matrix)
    series = [finite_series(matrix[name]) for name in names]
    if type(blocks) is not int or blocks < 4 or blocks > 12 or blocks % 2:
        raise ValueError("CSCV requires an even block count from 4 through 12")
    if len({len(row) for row in series}) > 1:
        raise ValueError("PBO trials must use aligned evaluation units")
    if len(series) < 5 or len(series[0]) < blocks * 5:
        return NOT_COMPUTABLE
    # Use every aligned observation when the calendar length is not divisible
    # by the prescribed block count. Within a split the mean and sum orderings
    # agree because every trial uses exactly the same observations and count.
    edges = [i * len(series[0]) // blocks for i in range(blocks + 1)]
    sums = [[sum(row[start:end]) for start, end in zip(edges, edges[1:])] for row in series]
    logits = []
    for train in combinations(range(blocks), blocks // 2):
        ins = [sum(row[j] for j in train) for row in sums]
        outs = [sum(row[j] for j in range(blocks) if j not in train) for row in sums]
        finite_series(ins)
        finite_series(outs)
        winner = max(range(len(ins)), key=ins.__getitem__)
        value = outs[winner]
        rank = 1 + sum(x < value for x in outs) + (outs.count(value) - 1) / 2
        fraction = rank / (len(outs) + 1)
        logits.append(log(fraction / (1 - fraction)))
    return dict(probability=sum(x <= 0 for x in logits) / comb(blocks, blocks // 2),
                median_logit=median(logits), combinations=len(logits))
