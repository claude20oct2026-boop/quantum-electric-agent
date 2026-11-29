---
name: calculation-visual
description: Shows math calculations visually in the Windows Calculator app. It opens Calculator, presses the buttons for the expression one by one so the user can watch, and presses equals. Use this whenever the user gives a math calculation or arithmetic exercise to work out, such as "what's 245*17", "calculate (3+4)^2/7", "how much is 15% of 80", "sqrt(144)+5!", "12:4+3=?", "sin 30 + cos 60", or a short word problem that comes down to a number (prices, totals, averages, unit counts), even if they never mention the calculator. Not for algebra with unknowns, proofs, or writing code that does math.
---

# Calculation visual

When the user gives you a calculation, they want to see it worked out in the real Calculator app on their screen, not just read a number in chat. The bundled script does the following:

1. Opens Calculator, or reuses the window that's already open.
2. Switches it to Scientific mode and clears it.
3. Presses each button with a short pause, so the user can watch the expression being entered.
4. Presses `=` and prints what Calculator shows.

## Steps

1. **Turn the exercise into one expression** using the syntax below. For a word problem, work out the arithmetic first: "3 shirts at 45.90 and a 12.50 hat" becomes `3*45.9+12.5`. Where you can, keep the user's own order and parentheses, since that's what they will recognise on screen.
2. **Run the script.** The path is relative to this skill's directory:
   ```
   powershell -NoProfile -ExecutionPolicy Bypass -File "<this skill's directory>/scripts/open_in_calculator.ps1" -Expression "(3+4)^2/7"
   ```
   Trig angles are in degrees by default, which is what school exercises like `sin 30` mean. Add `-Angle rad` when the angles are in radians, for example `sin(pi/6)`.
3. **Check the result.** The script prints:
   ```
   Expression : (3+4)^2/7
   Calculator : (3 + 4) ^ 2 ÷ 7=
   Result     : 7
   ```
   `Result` is the number on the display. `Calculator` is Calculator's screen-reader text for the expression, so it can read oddly, for example "negate(...)" or "sine degrees (30)". That's expected. Also work out the answer yourself. If the two don't match, the expression was probably translated wrong: fix it and run again rather than reporting a wrong number.
4. **Reply briefly.** Give the answer and say it's shown in Calculator. If you rewrote the exercise (a percentage, a word problem, a root), also show the expression you entered so the user can match it to the screen.

If the message has several separate exercises, run the script once for each, in order. Each run replaces the display, but Calculator's History panel keeps the earlier ones, so the user can still see them all.

## Expression syntax

| Write | Meaning | Notes |
|---|---|---|
| `+ - * /` | arithmetic | `x` between numbers, `×`, `÷` and `:` also work |
| `^` | power | `**` also works; `2^3^2` is read as `2^(3^2)` |
| `( )` | grouping | `[ ]` and `{ }` also work |
| `5!` | factorial | |
| `17 mod 5` | remainder | |
| `sqrt(x)` | square root | |
| `log(x)`, `ln(x)` | log base 10, natural log | |
| `sin cos tan asin acos atan` | trigonometry | degrees unless `-Angle rad` |
| `abs(x)`, `exp(x)` | absolute value, e^x | |
| `pi`, `e` | constants | |
| `15%` | 15/100 | see percentages below |
| `2(3+4)`, `2pi` | implicit multiplication | |

Negative numbers work anywhere (`-5+3`, `2*-3`, `2^-3`), and `-2^2` gives -4, following the usual math convention.

### Rewrite these before entering them

- **Percentages.** `%` only means "divide by 100", so write out the arithmetic the user means. "15% of 80" becomes `15%*80` or `80*15/100`. "80 plus 10%" becomes `80*1.1`; `80+10%` would give 80.1.
- **Other roots.** The cube root of 27 becomes `27^(1/3)`. An n-th root becomes `x^(1/n)`.
- **Logs in another base.** log₂(8) becomes `log(8)/log(2)`.
- **Mixed numbers.** 2½ becomes `(2+1/2)`.
- **Equations with an unknown,** such as 2x+3=11. Solve them in chat. If the last step is plain arithmetic, such as `(11-3)/2`, show that step in Calculator.
- **Commas.** `1,250.75` works, because the comma is read as a thousands separator. If the user writes a comma as the decimal point ("3,5"), enter `3.5`.
- **ASCII only.** Write `sqrt`, `pi` and `*` rather than √, π and ×, because PowerShell can garble non-ASCII characters passed on the command line.

## Why it works this way

- **Scientific mode is always used,** because Standard mode ignores the order of operations: it would compute `2+3*4` as 20.
- **The script presses Calculator's buttons through Windows UI Automation instead of typing keystrokes.** If the user clicks into another window while the expression is being entered, nothing gets typed into their editor.
- **Two options help with long expressions.** `-DelayMs` sets the pause between presses (default 120 ms); lower it for long expressions. `-DryRun` prints the planned button presses without touching Calculator, which helps when an expression fails to parse.

## If something goes wrong

- **"Unsupported word" or "Unsupported character":** rewrite the expression using the syntax above.
- **"Calculator did not open":** Calculator may not be installed (`winget install 9WZDNCRFHVN5` installs it from the Microsoft Store). Tell the user, and give the answer in chat.
- **The display shows an error** such as "Cannot divide by zero" or "Invalid input": that's the real result of the expression. Explain it to the user.
