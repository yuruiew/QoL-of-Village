param([string]$ExePath)
# QoL 安装器辅助：读取 village.exe 前 64KB 的 SHA-256 前 8 字节（tag）
# 输出一行 ASCII：OK <size> <tag>  /  SHORT <size>  /  ERR
$ErrorActionPreference = 'Stop'
try {
    $fs = [System.IO.File]::Open($ExePath,
        [System.IO.FileMode]::Open,
        [System.IO.FileAccess]::Read,
        [System.IO.FileShare]::ReadWrite)
    try {
        $size = $fs.Length
        $buf = New-Object byte[] 65536
        $n = 0
        while ($n -lt 65536) {
            $r = $fs.Read($buf, $n, 65536 - $n)
            if ($r -le 0) { break }
            $n += $r
        }
    } finally {
        $fs.Close()
    }
    if ($n -lt 65536) {
        [Console]::Out.WriteLine("SHORT " + $size)
        exit 0
    }
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        $hash = $sha.ComputeHash($buf, 0, 65536)
    } finally {
        $sha.Dispose()
    }
    $sb = New-Object System.Text.StringBuilder
    for ($i = 0; $i -lt 8; $i++) {
        [void]$sb.Append($hash[$i].ToString('X2'))
    }
    [Console]::Out.WriteLine("OK " + $size + " " + $sb.ToString())
} catch {
    [Console]::Out.WriteLine("ERR")
}
