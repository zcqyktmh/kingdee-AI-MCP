# 把销售汇总报表插件放进金蝶 mservice 并重启（在 Windows 上执行）
# 用法：powershell -ExecutionPolicy Bypass -File .\deploy-report-plugin.ps1
param(
    [string]$Namespace = "kd-cosmic-xk",
    [string]$WslDistro = "galaxyship",
    [string]$JarPath = "$PSScriptRoot\build\mcp-sales-report-plugin.jar"
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path -LiteralPath $JarPath)) { throw "找不到 jar：$JarPath" }

# Windows 路径转 WSL 路径，例如 D:\mcp\x.jar -> /mnt/d/mcp/x.jar
$drive = $JarPath.Substring(0, 1).ToLower()
$wslJar = "/mnt/$drive" + ($JarPath.Substring(2) -replace '\\', '/')

Write-Host "1) 查找 mservice 的 pod ..."
$allPods = wsl -d $WslDistro -- kubectl -n $Namespace get pods --no-headers -o custom-columns=":metadata.name"
if ($LASTEXITCODE -ne 0) { throw "kubectl 查询失败，请确认 WSL 里能连上集群" }
$pods = @($allPods | Where-Object { $_ -match 'mservice' })
if (-not $pods.Count) { throw "没有找到名字里带 mservice 的 pod，请把 kubectl get pods 的输出发给我" }
$pods | ForEach-Object { Write-Host "   - $_" }

Write-Host "2) 复制 jar 到 /mservice/lib/cus ..."
foreach ($pod in $pods) {
    wsl -d $WslDistro -- kubectl -n $Namespace exec $pod -- mkdir -p /mservice/lib/cus
    wsl -d $WslDistro -- kubectl -n $Namespace cp "$wslJar" "${pod}:/mservice/lib/cus/"
    if ($LASTEXITCODE -ne 0) { throw "复制到 $pod 失败" }
    Write-Host "   - $pod 已复制"
}

Write-Host "3) 重启 pod 让插件生效 ..."
foreach ($pod in $pods) {
    wsl -d $WslDistro -- kubectl -n $Namespace delete pod $pod
}
Write-Host "完成。等 1-2 分钟 pod 重新就绪后告诉我，我去启用插件并验证报表查询。"
Write-Host "提示：/mservice/lib/cus 是临时目录，pod 被重新创建后 jar 会丢；验证通过后我再用 ConfigMap 方式做持久化。"
