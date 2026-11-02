# Select JDK 25 for the current PowerShell session only. Usage: . .\scripts\env.ps1
$jdk = Get-ChildItem 'C:\Program Files\Eclipse Adoptium' -Directory -Filter 'jdk-25*' -ErrorAction SilentlyContinue |
	Sort-Object Name -Descending | Select-Object -First 1
if (-not $jdk) {
	Write-Error 'JDK 25 not found. Install it with: winget install --id EclipseAdoptium.Temurin.25.JDK'
	return
}
$env:JAVA_HOME = $jdk.FullName
$env:PATH = "$($jdk.FullName)\bin;$env:PATH"
java -version
