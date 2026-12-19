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

