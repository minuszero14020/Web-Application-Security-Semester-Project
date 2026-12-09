$ErrorActionPreference = 'Stop'
$base = 'http://localhost:5000/api'
$tag = [guid]::NewGuid().ToString('N').Substring(0, 8)
$username = "smoke_$tag"
$email = "$username@clinic.local"
$patient = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$doctor = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$admin = New-Object Microsoft.PowerShell.Commands.WebRequestSession

function Assert($condition, $message) { if (-not $condition) { throw $message }; Write-Output "PASS $message" }
function PostJson($url, $body, $session) { Invoke-RestMethod $url -Method Post -ContentType 'application/json' -Body ($body | ConvertTo-Json -Depth 8) -WebSession $session }

$reg = PostJson "$base/auth/register" @{username=$username;email=$email;password='Smoke123!';full_name='Synthetic Smoke Patient';phone='000'} $patient
Assert ($reg.user.role -eq 'patient') 'POST /auth/register'
$login = PostJson "$base/auth/login" @{username=$username;password='Smoke123!'} $patient
Assert ($login.message -eq 'Login successful') 'POST /auth/login patient'
$me = Invoke-RestMethod "$base/users/me" -WebSession $patient
Assert ($me.user.username -eq $username) 'GET /users/me'
$updated = Invoke-RestMethod "$base/users/me" -Method Put -ContentType 'application/json' -Body '{"phone":"111"}' -WebSession $patient
Assert ($updated.user.phone -eq '111') 'PUT /users/me'
$doclist = Invoke-RestMethod "$base/doctors?q=cardio"
Assert ($doclist.doctors.Count -gt 0) 'GET /doctors?q=cardio'
$appointments = Invoke-RestMethod "$base/appointments" -WebSession $patient
Assert ($null -ne $appointments.appointments) 'GET /appointments'
$appt = PostJson "$base/appointments" @{doctor_id=2;appointment_date='2026-12-07 10:00:00';symptoms='synthetic smoke symptom'} $patient
Assert ($appt.appointment.status -eq 'REQUESTED') 'POST /appointments'
$dl = PostJson "$base/auth/login" @{username='doctor_a';password='DoctorA@123'} $doctor
Assert ($dl.message -eq 'Login successful') 'POST /auth/login doctor'
foreach ($state in @('CONFIRMED','COMPLETED')) {
  $status = Invoke-RestMethod "$base/appointments/$($appt.appointment.id)/status" -Method Patch -ContentType 'application/json' -Body (@{status=$state}|ConvertTo-Json) -WebSession $doctor
  Assert ($status.appointment.status -eq $state) "PATCH /appointments/{id}/status $state"
}
$record = PostJson "$base/records" @{appointment_id=$appt.appointment.id;diagnosis='synthetic';prescription='synthetic';internal_notes='synthetic'} $doctor
Assert ($record.record.id -gt 0) 'POST /records'
$readrecord = Invoke-RestMethod "$base/records/$($record.record.id)" -WebSession $patient
Assert ($readrecord.record.id -eq $record.record.id) 'GET /records/{id}'
$sample = Join-Path $env:TEMP "lab-$tag.txt"
Set-Content -LiteralPath $sample -Value 'synthetic lab report' -NoNewline
$uploaded = Invoke-WebRequest "$base/records/$($record.record.id)/files" -Method Post -Form @{file=Get-Item $sample} -WebSession $doctor
Assert ($uploaded.StatusCode -eq 201) 'POST /records/{id}/files'
$file = ($uploaded.Content | ConvertFrom-Json).file
$download = Invoke-WebRequest "$base/files/$($file.id)" -WebSession $patient
Assert ($download.StatusCode -eq 200) 'GET /files/{id}'
Remove-Item -LiteralPath $sample -Force
$alogin = PostJson "$base/auth/login" @{username='admin';password='Admin@123'} $admin
Assert ($alogin.message -eq 'Login successful') 'POST /auth/login admin'
$users = Invoke-RestMethod "$base/admin/users" -WebSession $admin
Assert ($users.users.Count -gt 0) 'GET /admin/users'
$roleChanged = Invoke-RestMethod "$base/admin/users/$($reg.user.id)/role" -Method Patch -ContentType 'application/json' -Body '{"role":"doctor"}' -WebSession $admin
Assert ($roleChanged.user.role -eq 'doctor') 'PATCH /admin/users/{id}/role'
$roleRestored = Invoke-RestMethod "$base/admin/users/$($reg.user.id)/role" -Method Patch -ContentType 'application/json' -Body '{"role":"patient"}' -WebSession $admin
Assert ($roleRestored.user.role -eq 'patient') 'PATCH /admin/users/{id}/role restore'
$logs = Invoke-RestMethod "$base/admin/audit-logs" -WebSession $admin
Assert ($null -ne $logs.audit_logs) 'GET /admin/audit-logs'
$logout = Invoke-RestMethod "$base/auth/logout" -Method Post -WebSession $patient
Assert ($logout.message -like 'Logged out*') 'POST /auth/logout'
Write-Output "SMOKE PASS user=$username appointment=$($appt.appointment.id) record=$($record.record.id) file=$($file.id)"
