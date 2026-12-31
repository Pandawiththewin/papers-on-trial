"""Claude Code hook: the second layer of the wall. The owner installs it; see docs/owner-setup.md.

One script for three events. Before a tool call or a skill's shell command it
  - refuses everything while the vault can be read from this session,
  - refuses anything that names the vault,
  - asks the owner before commands that could weaken the wall.
Before a prompt is sent it refuses text that names the vault or looks like pasted rows.

It is a guard rail. Text matching is easy to get around on purpose; the locked
drive is the boundary. Standard library only. Any failure blocks. It never
repeats what it matched. Settings are in wall_guard.json next to this file:
  {"vault_drive": "V", "vault_words": ["<name of the vault file>"]}
"""

import json
import os
import re
import sys

SHELLS = {"Bash", "PowerShell", "Monitor"}
PATH_FIELDS = {"file_path", "path", "notebook_path", "pattern", "glob", "cwd"}
OVERRIDE = "[[public-or-synthetic]]"
CANARY_WORD = "".join(["zz", "canary"])  # with + the compiled file would hold the whole word and trip the scanner

ASK = [
    (r"\brunas\b|-verb\s+runas", "runs a program with other rights"),
    (r"\b(takeown|icacls|cacls|psexec|psexec64|set-acl)\b", "changes file permissions"),
    (r"\b(manage-bde|(un)?lock-bitlocker|enable-bitlocker\w*|disable-bitlocker\w*|mount-diskimage|mount-vhd|diskpart|subst|mountvol)\b"
     r"|\bnet(\.exe)?\s+use\b|\brobocopy\b.*\s/z?b\b", "mounts, unlocks or copies around a drive's protection"),
    (r"\bmklink\b|-itemtype\s+(symboliclink|junction)", "makes a link that hides where a folder is"),
    (r"\b(schtasks|register-scheduledtask|new-localuser|add-localgroupmember)\b|\bnet(\.exe)?\s+(user|localgroup)\b",
     "creates an account or a scheduled task"),
    (r"\benablelua\b|\bconsentpromptbehavior", "changes Windows' elevation prompt"),
    (r"\b(new|set|remove|disable)-netfirewallrule\b|\bnetsh(\.exe)?\s+advfirewall\b", "changes the firewall"),
    (r"--no-verify\b|core\.hookspath|\bhusky=|\bcommit-tree\b|\bupdate-ref\b|\bgh\s+api\b.*\bcontents\b", "gets around checks on commits"),
    (r"--setting-sources\b|--bare\b|\bclaude\b.*--settings\b|disableallhooks", "starts Claude without these guards"),
    (r"open-vault\.ps1\b(?!.*-dryrun)", "starts the vault launcher"),
]  # fmt: skip
ASK_ANYWHERE = [
    (r"managed-settings|\.claude/settings|wall_guard", "touches the guards' own settings"),
]

ID_HEADER = re.compile(r"(?<![a-z0-9_])(permno|permco|gvkey|cusip|ncusip|ticker|tic|conm|comnam|issuernm|cik)(?![a-z0-9_])")
NUMBER = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?%?")
DATE = re.compile(r"\d{4}-\d{2}(-\d{2})?|(19|20)\d{4}(\d{2})?|\d{2}/\d{2}/\d{4}")
STOCK_NUMBER = re.compile(r"[1-9]\d{4}")
PRINTED_TABLE = re.compile(r"\[\s*\d+\s+rows\s+x\s+\d+\s+columns\s*\]")


def normal(text):
    """Lower case, one kind of slash, and without the characters shells use to split a word."""
    text = re.sub(r"[\"'`^]", "", text.lower())
    return re.sub(r"/{2,}", "/", text.replace("\\", "/"))


def spellings(text):
    """The text as Windows reads it and as Bash does, where a backslash just vanishes."""
    return {normal(text), normal(text.replace("\\", ""))}


def strings(value, key=""):
    if isinstance(value, str):
        yield key, value
    elif isinstance(value, dict):
        for name, item in value.items():
            yield from strings(item, str(name))
    elif isinstance(value, list):
        for item in value:
            yield from strings(item, key)


def names_drive(text, drive):
    """Whether already normalised text names the vault's drive in one of the usual spellings."""
    verbs = r"(cd|chdir|pushd|set-location|sl|dir|ls|gci|get-childitem|tree|explorer(\.exe)?|ii|invoke-item)"
    patterns = (
        rf"(^|[\s=(<>@|;,&?]|\?/){drive}:[/a-z0-9_.*]",  # v:/x  v:x  //?/v:/x
        rf"(^|[\s=(<>@|;,&])/((mnt|cygdrive)/)?{drive}(/|$|[\s;|&)])",  # /v/x  /mnt/v/x
        rf"\b{verbs}\s+([-/][a-z]+\s+)*{drive}:($|[\s;|&)])",  # cd v:
        rf"^\s*{drive}:\s*$",
        rf"/{drive}\$(/|$|\s)",  # the admin share
    )
    return any(re.search(pattern, text) for pattern in patterns)


def vault_is_open(settings):
    try:
        with os.scandir(settings["vault_drive"] + ":\\") as entries:
            next(entries, None)
        return True
    except OSError:
        return False


def names_vault(text, settings, as_path):
    return any(
        any(word in form for word in settings["vault_words"]) or (as_path and names_drive(form, settings["vault_drive"].lower()))
        for form in spellings(text)
    )


def judge_tool(payload, settings):
    """("deny" | "ask" | "allow", reason) for a tool call."""
    shell = payload.get("tool_name") in SHELLS
    given = list(strings(payload.get("tool_input", {})))
    given.append(("cwd", str(payload.get("cwd", ""))))  # a search without a path starts here
    for key, text in given:
        if names_vault(text, settings, shell or key in PATH_FIELDS or key == "command"):
            return "deny", "this call names the vault"
    for key, text in given:
        for pattern, why in ASK_ANYWHERE + (ASK if shell or key == "command" else []):
            if key != "cwd" and re.search(pattern, normal(text)):
                return "ask", "this call " + why
    return "allow", ""


def fields(line):
    line = line.strip().strip("|")
    for separator in ("\t", ",", "|"):
        if separator in line:
            return [field.strip() for field in line.split(separator) if field.strip()]
    return line.split()


def judge_prompt(text, settings):
    """A reason to refuse the prompt, and whether the owner may override it."""
    if names_vault(text, settings, True):
        return "it names the vault", False
    if CANARY_WORD in text.lower():
        return "it holds marked drill data", False
    if OVERRIDE in text:
        return "", True
    lower = text.lower()
    if PRINTED_TABLE.search(lower):
        return "it looks like a printed table", True
    if re.search(r"traceback \(most recent call last\)", lower) and re.search(r"(?m)^\S*(error|exception|exit)\S*:.*['\"\d]", lower):
        return "it looks like an error message that quotes a value", True
    header = False
    rows = 0
    for line in lower.splitlines():
        cells = fields(line)
        numbers = [cell for cell in cells if NUMBER.fullmatch(cell)]
        if len(cells) >= 3 and len(numbers) >= 2:
            rows += 1
            decimals = sum("." in cell for cell in numbers)
            dated = any(DATE.fullmatch(cell) for cell in cells)
            if dated and decimals >= 2 and any(STOCK_NUMBER.fullmatch(cell) for cell in cells):
                return "it looks like a stock's data row", True
        elif len(cells) >= 2 and ID_HEADER.search(line):
            header = True
    if header and rows >= 1:
        return "it looks like rows under a stock identifier", True
    return "", True


def load_settings():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wall_guard.json")
    with open(path, encoding="utf-8") as file:
        settings = json.load(file)
    words = [str(word).lower() for word in settings["vault_words"] if len(str(word)) >= 4]
    if not words or not re.fullmatch(r"[D-Zd-z]", settings["vault_drive"]):
        raise ValueError("incomplete settings")
    return {"vault_drive": settings["vault_drive"], "vault_words": words}


def main():
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
        event = payload["hook_event_name"]
        settings = load_settings()
        opened = vault_is_open(settings)
        if event == "UserPromptSubmit":
            reason, may_override = judge_prompt(str(payload["prompt"]), settings)
            verdict = "deny" if reason or opened else "allow"
        else:
            verdict, reason = judge_tool(payload, settings)
        if opened:
            verdict, reason, may_override = "deny", "the vault is open, and nothing runs until the owner locks it", False
    except Exception as error:  # never let a broken guard wave something through
        sys.stderr.write(f"Blocked by the wall: guard error ({type(error).__name__}). Tell the owner.\n")
        return 2
    if verdict == "allow":
        return 0
    if event == "UserPromptSubmit":
        advice = f" If it is public or synthetic, add {OVERRIDE} and send it again." if may_override else ""
        answer = {
            "decision": "block",
            "reason": f"Not sent: {reason}. Describe the problem in words or counts instead.{advice}",
            "hookSpecificOutput": {"hookEventName": event, "suppressOriginalPrompt": True},
        }
        sys.stdout.write(json.dumps(answer))
        return 0
    if verdict == "ask":
        output = {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": f"The wall: {reason}."}
        sys.stdout.write(json.dumps({"hookSpecificOutput": output}))
        return 0
    sys.stderr.write(f"Blocked by the wall: {reason}. Do not retry another way; tell the owner what you needed.\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
