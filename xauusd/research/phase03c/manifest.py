"""Immutable canonical declarations for integrated synthetic candidate selection."""

from dataclasses import asdict, dataclass
import json
import re

from ..config import Config, EXPERIMENTS, TIMEFRAMES, canonical_json, load_config, positive_number
from .protocol import digest, load_config as load_protocol

VERSION = "2.0.0"
SCORING = "CLOSED_TRADE_EXPECTANCY_USD"
NEWS = "SYNTHETIC_VERSIONED_BLACKOUT_V1"


@dataclass(frozen=True)
class ExecutionConfig:
    initial_equity: float
    resolution: str = "tick"
    entry_wait_seconds: int = 60
    tick_gap_seconds: int = 60

    def __post_init__(self):
        if (not positive_number(self.initial_equity)
                or type(self.resolution) is not str or self.resolution not in ("tick", "M1")
                or any(type(n) is not int or not 0 < n <= 86400
                       for n in (self.entry_wait_seconds, self.tick_gap_seconds))):
            raise ValueError("invalid walk-forward execution configuration")


@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    strategy_id: str
    timeframe: int
    source_sha: str
    strategy_config_json: str
    strategy_config_hash: str
    execution_config_json: str
    execution_config_hash: str

    @classmethod
    def freeze(cls, candidate_id, strategy_id, timeframe, cfg, execution, *, source_sha):
        if type(cfg) is not Config or type(execution) is not ExecutionConfig:
            raise ValueError("expected strategy and execution configurations")
        strategy_config = asdict(cfg)
        execution_config = asdict(execution)
        return cls(candidate_id, strategy_id, timeframe, source_sha,
                   canonical_json(strategy_config), digest(strategy_config),
                   canonical_json(execution_config), digest(execution_config))

    def configurations(self):
        strategy = json.loads(self.strategy_config_json)
        execution = json.loads(self.execution_config_json)
        if (canonical_json(strategy) != self.strategy_config_json
                or canonical_json(execution) != self.execution_config_json
                or digest(strategy) != self.strategy_config_hash
                or digest(execution) != self.execution_config_hash):
            raise ValueError("candidate configuration hash mismatch")
        return Config(**strategy), ExecutionConfig(**execution)


@dataclass(frozen=True)
class CandidateManifest:
    source_sha: str
    candidates: tuple[Candidate, ...]
    manifest_hash: str

    @classmethod
    def freeze(cls, candidates, *, source_sha):
        entries = tuple(candidates)
        if any(type(entry) is not Candidate or type(entry.candidate_id) is not str for entry in entries):
            raise ValueError("invalid manifest candidate")
        entries = tuple(sorted(entries, key=lambda entry: entry.candidate_id))
        manifest = cls(source_sha, entries, digest(cls._payload(source_sha, entries)))
        manifest.validate()
        return manifest

    @staticmethod
    def _payload(source_sha, entries):
        return dict(schema_version=VERSION, source_sha=source_sha, scoring=SCORING,
                    news_fixture=NEWS, candidates=[asdict(entry) for entry in entries])

    def as_dict(self):
        return dict(self._payload(self.source_sha, self.candidates), manifest_hash=self.manifest_hash)

    def validate(self):
        if (type(self.source_sha) is not str or not re.fullmatch(r"[0-9a-f]{40}", self.source_sha)
                or type(self.candidates) is not tuple
                or not 1 <= len(self.candidates) <= len(EXPERIMENTS) * len(TIMEFRAMES)
                or any(type(entry) is not Candidate for entry in self.candidates)):
            raise ValueError("invalid candidate manifest")
        ids, identities, equities = [], set(), set()
        strategy_hash = load_config().hash
        for entry in self.candidates:
            if (type(entry.candidate_id) is not str
                    or not re.fullmatch(r"[A-Za-z0-9_.-]+", entry.candidate_id)
                    or type(entry.strategy_id) is not str or entry.strategy_id not in EXPERIMENTS
                    or type(entry.timeframe) is not int or entry.timeframe not in TIMEFRAMES
                    or entry.source_sha != self.source_sha
                    or any(type(field) is not str for field in (
                        entry.source_sha, entry.strategy_config_json, entry.strategy_config_hash,
                        entry.execution_config_json, entry.execution_config_hash))):
                raise ValueError("invalid candidate identity")
            ids.append(entry.candidate_id)
            cfg, config = entry.configurations()
            identity = (entry.strategy_id, entry.timeframe)
            if (identity in identities or entry.candidate_id != f"{entry.strategy_id}-M{entry.timeframe}"
                    or cfg.hash != strategy_hash or config != ExecutionConfig(10_000, **load_protocol()["execution"])):
                raise ValueError("candidate outside frozen family")
            identities.add(identity)
            equities.add(config.initial_equity)
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate candidate ID")
        if ids != sorted(ids) or digest(self._payload(self.source_sha, self.candidates)) != self.manifest_hash:
            raise ValueError("candidate manifest hash mismatch")
        if len(equities) != 1:
            raise ValueError("all accounts require the same initial equity")

    def resolve(self, candidate_id):
        for entry in self.candidates:
            if entry.candidate_id == candidate_id:
                return entry
        raise ValueError("unregistered candidate ID")
