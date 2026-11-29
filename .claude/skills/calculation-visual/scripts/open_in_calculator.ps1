<#
.SYNOPSIS
  Enters a math expression into the Windows Calculator app (Scientific mode) and presses "=".

.DESCRIPTION
  Parses the expression, then presses Calculator's own buttons through UI Automation, one by one,
  so the user can watch the calculation being entered. Nothing goes through the keyboard, so a
  stray keystroke can never land in another window. Prints what Calculator shows at the end.

  Supported syntax (ASCII):
    numbers      12   3.5   .5   1e6
    operators    +  -  *  /  ^  mod        (also x between numbers, ** for power, : for divide)
    grouping     ( )   [ ]   { }
    postfix      5!  (factorial)     15%  (means 15/100)
    functions    sqrt  sin cos tan  asin acos atan  log (base 10)  ln  abs  exp (e^x)
    constants    pi  e
    implicit *   2(3+4)   2pi   3sqrt(2)

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File open_in_calculator.ps1 -Expression "(3+4)^2/7"
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File open_in_calculator.ps1 -Expression "sin(pi/6)" -Angle rad
#>
param(
  [Parameter(Mandatory = $true, Position = 0)][string]$Expression,
  [ValidateSet('deg', 'rad', 'grad')][string]$Angle = 'deg',
  [int]$DelayMs = 120,
  [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

# ---------------------------------------------------------------- normalize

function Get-NormalizedExpression([string]$s) {
  $map = @{
    [char]0x00D7 = '*'; [char]0x00B7 = '*'; [char]0x22C5 = '*'; [char]0x2219 = '*'; [char]0x2217 = '*'
    [char]0x00F7 = '/'; [char]0x2215 = '/'
    [char]0x2212 = '-'; [char]0x2013 = '-'; [char]0x2014 = '-'
    [char]0x03C0 = 'pi'; [char]0x221A = 'sqrt'; [char]0x00B2 = '^2'; [char]0x00B3 = '^3'
  }
  $sb = New-Object System.Text.StringBuilder
  foreach ($ch in $s.ToCharArray()) {
    if ($map.ContainsKey($ch)) { [void]$sb.Append($map[$ch]) } else { [void]$sb.Append($ch) }
  }
  $s = $sb.ToString()
  $s = $s -replace '\*\*', '^'
  $s = $s -replace '[\[\{]', '(' -replace '[\]\}]', ')'
  $s = $s -replace ':', '/'
  $s = $s -replace '(?<=\d),(?=\d{3}(?!\d))', ''                 # 1,000,000 -> 1000000
  $s = $s -replace '(?<=[\d\)!])\s*[xX]\s*(?=[\d\(.])', '*'      # 5 x 3 -> 5*3
  $s = $s -replace '[=?\s]+$', ''                                # trailing "= ?"
  $s = $s -replace '\s+', ''
  return $s
}

# ---------------------------------------------------------------- tokenize

$script:KnownWords = @('asin', 'acos', 'atan', 'sqrt', 'sin', 'cos', 'tan', 'log', 'ln', 'abs', 'exp', 'mod', 'pi', 'e')

function Get-Tokens([string]$s) {
  $tokens = New-Object System.Collections.ArrayList
  $i = 0
  while ($i -lt $s.Length) {
    $rest = $s.Substring($i)
    $m = [regex]::Match($rest, '^(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?')
    if ($m.Success) {
      $v = $m.Value
      if ($m.Groups[2].Success) {
        $v = ([decimal]::Parse($v, [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture)).ToString([Globalization.CultureInfo]::InvariantCulture)
      }
      [void]$tokens.Add(@{ k = 'num'; v = $v }); $i += $m.Length; continue
    }
    $c = $s[$i]
    if ('+-*/^'.IndexOf($c) -ge 0) { [void]$tokens.Add(@{ k = 'op'; v = [string]$c }); $i++; continue }
    if ($c -eq '(') { [void]$tokens.Add(@{ k = 'lp'; v = '(' }); $i++; continue }
    if ($c -eq ')') { [void]$tokens.Add(@{ k = 'rp'; v = ')' }); $i++; continue }
    if ($c -eq '!' -or $c -eq '%') { [void]$tokens.Add(@{ k = 'post'; v = [string]$c }); $i++; continue }
    if ($c -match '[a-zA-Z]') {
      $low = $rest.ToLowerInvariant()
      $hit = $null
      foreach ($w in $script:KnownWords) { if ($low.StartsWith($w)) { $hit = $w; break } }
      if (-not $hit) { throw "Unsupported word at '$rest'. Supported: $($script:KnownWords -join ', ')" }
      [void]$tokens.Add(@{ k = 'id'; v = $hit }); $i += $hit.Length; continue
    }
    throw "Unsupported character '$c' in '$s'"
  }
  return , $tokens
}

# ---------------------------------------------------------------- parse (recursive descent)

$script:toks = $null
$script:pos = 0

function Peek-Token { if ($script:pos -lt $script:toks.Count) { return $script:toks[$script:pos] } return $null }
function Read-Token { $t = Peek-Token; $script:pos++; return $t }
function New-Bin($op, $l, $r) { return @{ t = 'bin'; op = $op; l = $l; r = $r } }

function Read-Expr {
  $n = Read-Term
  while ($true) {
    $t = Peek-Token
    if ($t -and $t.k -eq 'op' -and ($t.v -eq '+' -or $t.v -eq '-')) {
      $null = Read-Token; $n = New-Bin $t.v $n (Read-Term)
    } else { break }
  }
  return $n
}

function Read-Term {
  $n = Read-Unary
  while ($true) {
    $t = Peek-Token
    if (-not $t) { break }
    if ($t.k -eq 'op' -and ($t.v -eq '*' -or $t.v -eq '/')) {
      $null = Read-Token; $n = New-Bin $t.v $n (Read-Unary)
    } elseif ($t.k -eq 'id' -and $t.v -eq 'mod') {
      $null = Read-Token; $n = New-Bin 'mod' $n (Read-Unary)
    } elseif ($t.k -eq 'lp' -or $t.k -eq 'num' -or $t.k -eq 'id') {
      $n = New-Bin '*' $n (Read-Unary)            # implicit multiplication: 2(3+4), 2pi
    } else { break }
  }
  return $n
}

function Read-Unary {
  $t = Peek-Token
  if ($t -and $t.k -eq 'op' -and $t.v -eq '-') { $null = Read-Token; return @{ t = 'neg'; a = (Read-Unary) } }
  if ($t -and $t.k -eq 'op' -and $t.v -eq '+') { $null = Read-Token; return (Read-Unary) }
  return (Read-Power)
}

function Read-Power {
  $base = Read-Postfix
  $t = Peek-Token
  if ($t -and $t.k -eq 'op' -and $t.v -eq '^') { $null = Read-Token; return (New-Bin '^' $base (Read-Unary)) }
  return $base
}

function Read-Postfix {
  $n = Read-Primary
  while ($true) {
    $t = Peek-Token
    if (-not ($t -and $t.k -eq 'post')) { break }
    $null = Read-Token
    if ($t.v -eq '!') {
      $n = @{ t = 'fact'; a = $n }
    } elseif ($n.t -eq 'num') {
      $pct = [decimal]::Parse($n.v, [Globalization.CultureInfo]::InvariantCulture) / 100
      $n = @{ t = 'num'; v = $pct.ToString([Globalization.CultureInfo]::InvariantCulture) }
    } else {
      $n = @{ t = 'group'; a = (New-Bin '/' $n @{ t = 'num'; v = '100' }) }
    }
  }
  return $n
}

function Read-Primary {
  $t = Read-Token
  if (-not $t) { throw 'The expression ends too early.' }
  if ($t.k -eq 'num') { return @{ t = 'num'; v = $t.v } }
  if ($t.k -eq 'lp') {
    $inner = Read-Expr
    $close = Read-Token
    if (-not $close -or $close.k -ne 'rp') { throw "Missing ')'." }
    return @{ t = 'group'; a = $inner }
  }
  if ($t.k -eq 'id') {
    if ($t.v -eq 'pi' -or $t.v -eq 'e') { return @{ t = 'const'; v = $t.v } }
    if ($t.v -eq 'mod') { throw "'mod' needs a number on its left." }
    $next = Peek-Token
    if ($next -and $next.k -eq 'lp') { $arg = Read-Primary } else { $arg = Read-Postfix }
    if ($t.v -eq 'exp') { return (New-Bin '^' @{ t = 'const'; v = 'e' } $arg) }
    return @{ t = 'func'; f = $t.v; a = $arg }
  }
  throw "Unexpected '$($t.v)'."
}

# ---------------------------------------------------------------- emit Calculator button presses

$script:seq = New-Object System.Collections.ArrayList
function Add-Press([string]$id) { [void]$script:seq.Add($id) }

$script:OpButtons = @{ '+' = 'plusButton'; '-' = 'minusButton'; '*' = 'multiplyButton'; '/' = 'divideButton'; '^' = 'powerButton'; 'mod' = 'modButton' }
$script:FuncButtons = @{
  sqrt = 'squareRootButton'; log = 'logBase10Button'; ln = 'logBaseEButton'; abs = 'absButton'
  sin = 'trig:sinButton'; cos = 'trig:cosButton'; tan = 'trig:tanButton'
  asin = 'trig:invsinButton'; acos = 'trig:invcosButton'; atan = 'trig:invtanButton'
}

function Get-Prec($op) { if ($op -eq '+' -or $op -eq '-') { return 1 } if ($op -eq '^') { return 3 } return 2 }

# A "simple" node leaves its value as Calculator's current operand, so a following unary
# button (sqrt, n!, +/-) applies to all of it without extra parentheses.
function Test-Simple($n) {
  switch ($n.t) {
    'num' { return $true }
    'const' { return $true }
    'func' { return $true }
    'neg' { return (Test-Simple $n.a) }
    'fact' { return (Test-Simple $n.a) }
  }
  return $false
}

function Add-Operand($a) {
  if ($a.t -eq 'group' -and (Test-Simple $a.a)) { Add-Node $a.a }
  elseif ((Test-Simple $a) -or $a.t -eq 'group') { Add-Node $a }
  else { Add-Press 'openParenthesisButton'; Add-Node $a; Add-Press 'closeParenthesisButton' }
}

function Add-Node($n) {
  switch ($n.t) {
    'num' {
      foreach ($ch in $n.v.ToCharArray()) {
        if ($ch -eq '.') { Add-Press 'decimalSeparatorButton' } else { Add-Press "num${ch}Button" }
      }
    }
    'const' { if ($n.v -eq 'pi') { Add-Press 'piButton' } else { Add-Press 'eulerButton' } }
    'group' { Add-Press 'openParenthesisButton'; Add-Node $n.a; Add-Press 'closeParenthesisButton' }
    'bin' {
      $p = Get-Prec $n.op
      if ($n.l.t -eq 'bin' -and (Get-Prec $n.l.op) -lt $p) { Add-Press 'openParenthesisButton'; Add-Node $n.l; Add-Press 'closeParenthesisButton' }
      else { Add-Node $n.l }
      Add-Press $script:OpButtons[$n.op]
      # Calculator evaluates equal precedence left to right, so 2^3^2 must become 2^(3^2).
      if ($n.r.t -eq 'bin' -and (Get-Prec $n.r.op) -le $p) { Add-Press 'openParenthesisButton'; Add-Node $n.r; Add-Press 'closeParenthesisButton' }
      else { Add-Node $n.r }
    }
    'neg' { Add-Operand $n.a; Add-Press 'negateButton' }
    'fact' { Add-Operand $n.a; Add-Press 'factorialButton' }
    'func' { Add-Operand $n.a; Add-Press $script:FuncButtons[$n.f] }
  }
}

# ---------------------------------------------------------------- build the plan

$normalized = Get-NormalizedExpression $Expression
if (-not $normalized) { throw 'The expression is empty.' }
$script:toks = Get-Tokens $normalized
$script:pos = 0
$tree = Read-Expr
if ($script:pos -lt $script:toks.Count) { throw "Could not understand the expression from '$($script:toks[$script:pos].v)' onward." }
Add-Node $tree
Add-Press 'equalButton'
$usesTrig = @($script:seq | Where-Object { $_ -like 'trig:*' }).Count -gt 0

Write-Output "Expression : $normalized"
if ($DryRun) {
  Write-Output "Presses    : $($script:seq -join ' ')"
  return
}

# ---------------------------------------------------------------- drive Calculator

Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$AE = [System.Windows.Automation.AutomationElement]
$Scope = [System.Windows.Automation.TreeScope]
$InvokeP = [System.Windows.Automation.InvokePattern]::Pattern
$ToggleP = [System.Windows.Automation.TogglePattern]::Pattern
$script:win = $null

function Find-Id([string]$id) {
  $cond = New-Object System.Windows.Automation.PropertyCondition($AE::AutomationIdProperty, $id)
  return $script:win.FindFirst($Scope::Descendants, $cond)
}

function Wait-Id([string]$id, [int]$seconds = 5) {
  $deadline = (Get-Date).AddSeconds($seconds)
  do {
    $el = Find-Id $id
    if ($el) { return $el }
    Start-Sleep -Milliseconds 150
  } while ((Get-Date) -lt $deadline)
  return $null
}

function Invoke-Element($el) { $el.GetCurrentPattern($InvokeP).Invoke() }

function Set-Toggle($el, [bool]$on) {
  $tp = $el.GetCurrentPattern($ToggleP)
  $isOn = $tp.Current.ToggleState -eq [System.Windows.Automation.ToggleState]::On
  if ($isOn -ne $on) { $tp.Toggle(); Start-Sleep -Milliseconds 250 }
}

function Get-CalcWindow {
  $cond = New-Object System.Windows.Automation.PropertyCondition($AE::NameProperty, 'Calculator')
  return $AE::RootElement.FindFirst($Scope::Children, $cond)
}

function Get-Display {
  $el = Find-Id 'CalculatorResults'
  if (-not $el) { return '' }
  return ($el.Current.Name -replace '^Display is\s*', '')
}

function Get-ExpressionText {
  $el = Find-Id 'CalculatorExpression'
  if (-not $el) { return '' }
  return ($el.Current.Name -replace '^Expression is\s*', '')
}

function Invoke-Trig([string]$buttonId) {
  # The trig buttons live in a flyout menu that sometimes redraws slowly, so retry a few times.
  $btn = $null
  for ($attempt = 0; $attempt -lt 3 -and -not $btn; $attempt++) {
    $trig = Wait-Id 'trigButton'
    if (-not $trig) { throw 'Could not find the Trigonometry menu in Calculator.' }
    Set-Toggle $trig $true
    $shift = Wait-Id 'trigShiftButton' 3
    $hyp = Find-Id 'hypShiftButton'
    if ($hyp) { Set-Toggle $hyp $false }
    if ($shift) { Set-Toggle $shift ($buttonId -like 'inv*') }
    $btn = Wait-Id $buttonId 2
  }
  if (-not $btn) { throw "Could not find Calculator button '$buttonId'." }
  Invoke-Element $btn
  Start-Sleep -Milliseconds 200
  # Leave the menu closed and the inverse toggle off, the way the user normally sees it.
  $shift = Find-Id 'trigShiftButton'
  if ($shift) { Set-Toggle $shift $false }
  $trig = Find-Id 'trigButton'
  if ($trig) { Set-Toggle $trig $false }
}

# 1. Find or open Calculator.
$script:win = Get-CalcWindow
if (-not $script:win) {
  Start-Process 'calc.exe'
  $deadline = (Get-Date).AddSeconds(15)
  while (-not $script:win -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 250; $script:win = Get-CalcWindow }
  if (-not $script:win) { throw 'Calculator did not open within 15 seconds.' }
}

# 2. Restore it if minimized and bring it to the front.
try {
  $wp = $script:win.GetCurrentPattern([System.Windows.Automation.WindowPattern]::Pattern)
  if ($wp.Current.WindowVisualState -eq [System.Windows.Automation.WindowVisualState]::Minimized) {
    $wp.SetWindowVisualState([System.Windows.Automation.WindowVisualState]::Normal)
  }
} catch {}
try { $script:win.SetFocus() } catch {}
if (-not (Wait-Id 'TogglePaneButton' 10)) { throw 'Calculator opened but its buttons are not available.' }

# 3. Scientific mode: Standard mode ignores operator precedence (2+3*4 would give 20).
$header = Find-Id 'Header'
if (-not ($header -and $header.Current.Name -like 'Scientific*')) {
  Invoke-Element (Find-Id 'TogglePaneButton')
  $item = Wait-Id 'Scientific'
  if (-not $item) { throw 'Could not find Scientific mode in the Calculator menu.' }
  $item.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Select()
  $deadline = (Get-Date).AddSeconds(5)
  do { Start-Sleep -Milliseconds 200; $header = Find-Id 'Header' } while (-not ($header -and $header.Current.Name -like 'Scientific*') -and (Get-Date) -lt $deadline)
  if (-not (Wait-Id 'equalButton')) { throw 'Could not switch Calculator to Scientific mode.' }
}

# 4. Angle unit, only when trig is involved. The button cycles deg -> rad -> grad.
if ($usesTrig) {
  for ($i = 0; $i -lt 3 -and -not (Find-Id "${Angle}Button"); $i++) {
    $cur = Find-Id 'degButton'
    if (-not $cur) { $cur = Find-Id 'radButton' }
    if (-not $cur) { $cur = Find-Id 'gradButton' }
    if (-not $cur) { break }
    Invoke-Element $cur
    Start-Sleep -Milliseconds 250
  }
}

# 5. Clear whatever was there before.
for ($i = 0; $i -lt 3; $i++) {
  $ce = Find-Id 'clearEntryButton'
  if ($ce) { Invoke-Element $ce; Start-Sleep -Milliseconds 80 }
  $c = Find-Id 'clearButton'
  if ($c) { Invoke-Element $c; Start-Sleep -Milliseconds 80 }
  if ((Get-Display) -eq '0' -and (Get-ExpressionText) -eq '') { break }
}

# 6. Press the buttons.
foreach ($id in $script:seq) {
  if ($id -like 'trig:*') { Invoke-Trig $id.Substring(5) }
  else {
    $el = Find-Id $id
    if (-not $el) { throw "Could not find Calculator button '$id'." }
    Invoke-Element $el
  }
  Start-Sleep -Milliseconds $DelayMs
}
Start-Sleep -Milliseconds 300

Write-Output "Calculator : $(Get-ExpressionText)"
Write-Output "Result     : $(Get-Display)"
