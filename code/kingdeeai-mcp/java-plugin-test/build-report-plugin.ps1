# 编译并打包报表数据插件
# 用法（在装有 JDK 的 Windows 机器上执行）：
#   powershell -File .\build-report-plugin.ps1 -SdkDirectory .\sdk -JarDirectory C:\path\to\mservice\lib -JavaRelease 17
param(
    [Parameter(Mandatory = $true)][string]$SdkDirectory,
    [Parameter(Mandatory = $true)][string]$JarDirectory,
    [string]$JavaRelease = "17",
    [string]$OutputJar = "$PSScriptRoot\build\mcp-sales-report-plugin.jar"
)

$ErrorActionPreference = "Stop"
$javac = "D:\android\jbr\bin\javac.exe"
if (-not (Test-Path $javac)) { $javac = "javac" }

$sources = @(
    (Join-Path $PSScriptRoot "src\SalesSummaryReportPlugin.java"),
    (Join-Path $PSScriptRoot "src\SalesOrderLineMerge.java")
)
$out = Join-Path $PSScriptRoot "build\classes-report"
New-Item -ItemType Directory -Force -Path $out | Out-Null

# 报表数据插件依赖报表运行时 jar，必须从目标 mservice 的 lib 目录补齐
$jars = @(Get-ChildItem -Path $JarDirectory -Filter *.jar -ErrorAction Stop | Select-Object -ExpandProperty FullName)
$jars += @(Get-ChildItem -Path $SdkDirectory -Filter *.jar | Select-Object -ExpandProperty FullName)
$classpath = ($jars -join ";")

& $javac -encoding UTF-8 --release $JavaRelease -cp $classpath -d $out $sources
if ($LASTEXITCODE -ne 0) { throw "javac 编译失败" }

New-Item -ItemType Directory -Force -Path (Split-Path $OutputJar) | Out-Null
if (Test-Path $OutputJar) { Remove-Item $OutputJar -Force }
& "D:\android\jbr\bin\jar.exe" --create --file $OutputJar -C $out .
if ($LASTEXITCODE -ne 0) { throw "打包失败" }

Write-Host "已生成 $OutputJar"
Write-Host "下一步：把 jar 放入 mservice 的 /mservice/lib（或按现有部署方式挂载），重启 Pod，"
Write-Host "然后在报表查询插件位置（targetType=REPORT_QUERY_PLUGIN）注册并启用，回读并运行验证。"
