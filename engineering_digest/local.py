"""Opt-in command-line editors. The parent alone renders and posts to Discord."""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def strict_schema(model):
    schema = model.model_json_schema()

    def visit(value):
        if isinstance(value, dict):
            value.pop("default", None)
            if "properties" in value:
                value["additionalProperties"] = False
                value["required"] = list(value["properties"])
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(schema)
    return schema


class LocalEditor:
    def __init__(self, provider):
        if provider not in ("claude", "codex"):
            raise ValueError("Unknown local editor")
        self.provider = provider

    def generate(self, prompt, schema):
        # Login is managed by the CLI. Do not pass webhook URLs, Gemini keys,
        # arbitrary API keys or credentials inherited from GitHub Actions.
        env = {k: os.environ[k] for k in ("HOME", "PATH", "LANG", "USER", "LOGNAME", "TMPDIR")
               if k in os.environ}
        contract = json.dumps(strict_schema(schema), ensure_ascii=False)
        instruction = "ツール・外部アクセス禁止。与えられた資料のみ参照し、JSONだけを返す。\n"
        with TemporaryDirectory(prefix="digest-editor-") as cwd:
            if self.provider == "codex":
                Path(cwd, "schema.json").write_text(contract, encoding="utf-8")
                argv = ["codex", "exec", "--skip-git-repo-check", "--ephemeral",
                        "--ignore-user-config", "--sandbox", "read-only",
                        "--disable", "shell_tool", "--disable", "unified_exec", "--disable", "apps",
                        "-c", 'web_search="disabled"', "--output-schema", "schema.json", "-"]
            else:
                argv = ["claude", "-p", "--restricted", "--tools", "", "--strict-mcp-config",
                        "--no-session-persistence", "--output-format", "text"]
                instruction += "必須のJSON Schema\n" + contract + "\n"
            try:
                result = subprocess.run(
                    argv, input=instruction + prompt, text=True, encoding="utf-8",
                    cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    check=True, timeout=300,
                )
            except (OSError, subprocess.SubprocessError):
                raise RuntimeError(f"Configure {self.provider} CLI and login, or check its usage limit") from None
        raw = result.stdout.strip()
        if raw.startswith("```") and raw.endswith("```"):
            raw = raw.partition("\n")[2][:-3].strip()
        return raw, self.provider
