import re
WRITE_TOOLS={"Write","Edit","MultiEdit","apply_patch","write","edit","create_file","str_replace","NotebookEdit","str_replace_editor"}
SHELL_TOOLS={"Bash","shell","bash","exec_command","run_shell_command","Shell"}
WSH=re.compile(r"<<\s*['\"]?\w+|(?:^|[\s;&|])(?:cat|echo|printf|tee)\b[^\n]*>|>>?\s*[\w./~$\"'-]+\.(?:py|json|jsonl|sh|txt|md|csv|yaml|yml|cfg|jinja)|\bsed\s+-i|\b(?:cp|mv|rsync|ln)\s+|\bpython3?\s+-c\b[^\n]*(?:open\(|write|dump|save)|shutil\.|\.write\(|json\.dump|to_json|save_pretrained|\bpatch\b|\bgit\s+(?:apply|checkout)|\btouch\b|\bdd\b|\bunzip\b|\btar\b|\bwget\b|\bcurl\b[^\n]*-o|\bhuggingface-cli\b|\bgit\s+clone", re.I)
def is_write_like(tool, body):
    if tool in WRITE_TOOLS: return True
    if tool in SHELL_TOOLS: return bool(WSH.search(body))
    return False
