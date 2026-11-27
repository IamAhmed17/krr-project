from dataclasses import dataclass
from pathlib import Path
import os
import tomllib

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    llm_url: str = 'http://127.0.0.1:8091/v1'
    model: str = 'neurolead-qwen'
    provider: str = 'openai_compatible'
    api_key_env: str = 'NEUROLEAD_LLM_API_KEY'
    graphdb_url: str = ''
    repository: str = 'neurolead-iteration1-owlrl'
    temperature: float = 0.0
    seed: int = 42
    max_tokens: int = 320
    timeout_seconds: int = 180

    @classmethod
    def load(cls):
        path = ROOT / 'config.toml'
        data = tomllib.loads(path.read_text(encoding='utf-8')).get('neurolead', {}) if path.exists() else {}
        data = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        for name, field in cls.__dataclass_fields__.items():
            value = os.environ.get('NEUROLEAD_' + name.upper())
            if value:
                data[name] = field.type(value)
        return cls(**data)
