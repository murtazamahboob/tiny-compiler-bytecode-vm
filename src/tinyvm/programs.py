"""Bundled Tiny programs with known, hand-checked outputs.

Every program here is fictional and self-contained. The demo and the
test suite run each one through both engines (bytecode VM and
tree-walking interpreter) and require identical output.
"""

FACTORIAL = """\
// Recursive factorial: prints 10! and 0!
fn fact(n) {
  if (n <= 1) {
    return 1;
  }
  return n * fact(n - 1);
}
print fact(10);
print fact(0);
"""

FIBONACCI = """\
// Fibonacci two ways: recursive fib(15), then iterative fib(20).
fn fib(n) {
  if (n < 2) {
    return n;
  }
  return fib(n - 1) + fib(n - 2);
}
fn fib_iter(n) {
  let a = 0;
  let b = 1;
  let i = 0;
  while (i < n) {
    let next = a + b;
    a = b;
    b = next;
    i = i + 1;
  }
  return a;
}
print fib(15);
print fib_iter(20);
"""

COLLATZ = """\
// Collatz: steps to reach 1 starting from 27 (known answer: 111).
fn collatz_steps(n) {
  let steps = 0;
  while (n != 1) {
    if (n % 2 == 0) {
      n = n / 2;
    } else {
      n = 3 * n + 1;
    }
    steps = steps + 1;
  }
  return steps;
}
print collatz_steps(27);
print collatz_steps(1);
"""

FIZZBUZZ = """\
// FizzBuzz 1..15. Tiny has no strings, so words are encoded:
// -1 = Fizz, -2 = Buzz, -3 = FizzBuzz, anything else prints itself.
let i = 1;
while (i <= 15) {
  if (i % 15 == 0) {
    print 0 - 3;
  } else {
    if (i % 3 == 0) {
      print 0 - 1;
    } else {
      if (i % 5 == 0) {
        print 0 - 2;
      } else {
        print i;
      }
    }
  }
  i = i + 1;
}
"""

GCD = """\
// Euclidean GCD with a global counter of loop iterations.
let calls = 0;
fn gcd(a, b) {
  while (b != 0) {
    let t = b;
    b = a % b;
    a = t;
    calls = calls + 1;
  }
  return a;
}
print gcd(1071, 462);
print calls;
"""

PRIMES = """\
// Count primes below 50 by trial division (known answer: 15).
fn is_prime(n) {
  if (n < 2) {
    return false;
  }
  let d = 2;
  while (d * d <= n) {
    if (n % d == 0) {
      return false;
    }
    d = d + 1;
  }
  return true;
}
let count = 0;
let n = 2;
while (n < 50) {
  if (is_prime(n)) {
    count = count + 1;
  }
  n = n + 1;
}
print count;
"""

# name -> (source, expected printed lines)
PROGRAMS = {
    "factorial": (FACTORIAL, ("3628800", "1")),
    "fibonacci": (FIBONACCI, ("610", "6765")),
    "collatz": (COLLATZ, ("111", "0")),
    "fizzbuzz": (
        FIZZBUZZ,
        ("1", "2", "-1", "4", "-2", "-1", "7", "8", "-1", "-2", "11", "-1", "13", "14", "-3"),
    ),
    "gcd": (GCD, ("21", "3")),
    "primes": (PRIMES, ("15",)),
}
