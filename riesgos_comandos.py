"""Advertencias orientativas, no una lista segura ni un sandbox de comandos."""
import re

RIESGOS = [(re.compile(rx, re.I), motivo) for rx, motivo in [
    (r"remove-item|\brm\b|\bdel\b|\brmdir\b|\brd\b|clear-content|\berase\b|git\s+clean", "puede borrar archivos"),
    (r"format-volume|\bformat\b|diskpart|clear-disk|\bmkfs|\bdd\b|cipher\s+/w", "puede borrar un disco completo"),
    (r"reg\s+(delete|add)|remove-itemproperty|set-itemproperty|bcdedit|set-executionpolicy|takeown|icacls|"
     r"net\s+user|netsh\s+.*\bset\b", "cambia la configuración o los permisos del sistema"),
    (r"shutdown|restart-computer|stop-computer", "apaga o reinicia el PC"),
    (r"stop-process|taskkill|\bkill\b|stop-service", "cierra programas o servicios"),
    (r"invoke-expression|\biex\b|downloadstring|invoke-webrequest|\biwr\b|\bcurl\b|\bwget\b|start-bitstransfer",
     "descarga o ejecuta algo de internet"),
    (r"git\s+push|npm\s+publish|vercel\b.*(--prod|deploy)|firebase\s+deploy", "publica cambios en internet"),
    (r"git\s+(reset\s+--hard|rebase|checkout\s+--|restore|pull|merge)", "mezcla o reescribe el historial de Git"),
]]


def riesgos_de(comando):
    return [motivo for rx, motivo in RIESGOS if rx.search(comando or "")]


# ------------------------------------------------- nivel de sandbox sugerido
# Comandos de lectura pura (sin escritura, sin subcomandos ejecutables).
# Lista deliberadamente corta: si un comando no está claro que solo lee,
# se sugiere "recursos" y punto — sobra garantía, falta honestidad.
_LECTORES = [re.compile(rx, re.I) for rx in (
    r"^git\s+(status|log|diff|show|branch|tag|remote|rev-parse|describe|blame|shortlog|reflog|ls-files|config\s+--get)",
    r"^(ls|pwd|cat|head|tail|wc|file|stat|which|where|whoami|hostname|uname|uptime|df|du|free|ps|env|printenv)\b",
    r"^(dir|type|echo|grep|rg|Get-ChildItem|Get-Content|Get-Location|Get-Date|Get-Process|Get-Service|"
    r"Get-Volume|Get-PSDrive|Get-ComputerInfo|Select-String|systeminfo|ipconfig|ifconfig|netstat|ping)\b",
    r"^(python3?|node|npm|pip3?)\s+(-[vV]|--version|list|show|ls)\b",
)]
_PELIGRO_LECTURA = re.compile(r"[<>]|\$\(|`|&&|\|\||;|\b(tee|sudo|doas|xargs)\b")


def nivel_sugerido(comando, proyecto=None):
    """Nivel de sandbox sugerido para un comando; orientativo y conservador.

    Con riesgos reconocidos o cualquier construcción que pueda escribir
    (redirección, subcomando, tee, sudo) sugiere "recursos": contención de
    árbol y recursos, sin prometer nada sobre el sistema de archivos. Solo
    sugiere "solo_lectura" cuando TODOS los segmentos del comando (sin
    tuberías raras) son lectores conocidos, y "workspace" para mutaciones de
    Git dentro de un proyecto. El nivel final lo aplica ejecutor.ejecutar.
    """
    if riesgos_de(comando):
        return "recursos"
    s = (comando or "").strip()
    if not s or _PELIGRO_LECTURA.search(s):
        return "recursos"
    segmentos = [seg.strip() for seg in s.split("|") if seg.strip()]
    if segmentos and all(any(rx.match(seg) for rx in _LECTORES) for seg in segmentos):
        return "solo_lectura"
    if proyecto and re.match(r"git\s+(add|commit|merge|restore|stash|switch|mv|rm|revert)\b", s, re.I):
        return "workspace"
    return "recursos"
