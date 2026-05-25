"""CC generator with Luhn and validation. gencc(BIN_or_pattern) -> cc|mm|yy|cvv."""
import datetime
import random
import re


def _luhn_check_digit(num_str: str) -> int:
    """Luhn check digit; C(L) in original."""
    digits = [int(d) for d in str(num_str)]
    odd = digits[-1::-2]
    even = digits[-2::-2]
    total = sum(odd)
    for d in even:
        total += sum(int(x) for x in str(d * 2))
    return total % 10


def _validation_d(x: str, t: int) -> bool:
    """D(x, t) - secondary validation."""
    def g(a_s, n):
        a_s = str(a_s)
        if n >= 1:
            return a_s[-n:]
        return ""

    def c(a_s, n, n2=None):
        a_s = str(a_s)
        n2 = n2 if n2 is not None and n2 != "" else len(a_s)
        n, n2 = int(n), int(n2)
        if n < 0:
            n += 1
        return a_s[n - 1 : n - 1 + n2]

    def b(x, t=1):
        x = str(x)
        if t > 0:
            while len(x) > t:
                x = str(sum(int(x[i]) for i in range(len(x))))
        else:
            for _ in range(abs(t)):
                x = str(sum(int(x[i]) for i in range(len(x))))
        return int(x)

    e = ""
    a = 1
    for h in range(1, len(x)):
        i = int(c(x, h, 1)) * int(c("21", a, 1))
        e += str(b(i))
        a += 1
        if a > len("21"):
            a = 1
    f = b(e, -1)
    return (10 * b(f, -1) - f) % 10 == int(g(x, 1))


def gencc(u: str) -> str:
    """
    Generate a valid CC line from BIN or pattern.
    U: BIN (6+ digits) or pattern with x (e.g. 411111xxxxxxxxxx), optionally |mm|yy|cvv.
    Returns: cc|mm|yy|cvv
    """
    parts = u.strip().split("|")
    base_number = re.sub(r"\D", "", parts[0])
    additional_values = [re.sub(r"\D", "", part) for part in parts[1:]]

    while len(base_number) < 16:
        base_number = base_number + "x"

    today = datetime.date.today()
    year_range = list(range(today.year + 1, today.year + 8))
    month = str(random.choice(list(range(1, 13)))).zfill(2)
    year = str(random.choice(year_range))
    cvc = str(random.randrange(1000)).zfill(3)

    attempts = 100
    while attempts > 0:
        attempts -= 1
        a = ""
        for b_char in base_number:
            if len(a) < 16 and b_char.lower() == "x":
                a += str(random.randint(0, 9))
            else:
                a += str(b_char)

        if _luhn_check_digit(a) == 0 and _validation_d(a, random.randint(0, 9)):
            month = str(random.choice(list(range(1, 13)))).zfill(2)
            year = str(random.choice(year_range))
            cvc = str(random.randrange(1000)).zfill(3)
            generated_parts = [a]
            if len(additional_values) >= 1:
                generated_parts.append(additional_values[0])
            else:
                generated_parts.append(month)
            if len(additional_values) >= 2:
                year_part = additional_values[1]
                generated_parts.append(f"20{year_part}" if len(year_part) == 2 else year[-2:])
            else:
                generated_parts.append(year[-2:])
            if len(additional_values) >= 3:
                generated_parts.append(additional_values[2])
            else:
                generated_parts.append(cvc)
            return "|".join(generated_parts)

    # fallback: last attempt
    month = str(random.choice(list(range(1, 13)))).zfill(2)
    year = str(random.choice(year_range))
    cvc = str(random.randrange(1000)).zfill(3)
    generated_parts = [a]
    if len(additional_values) >= 1:
        generated_parts.append(additional_values[0])
    else:
        generated_parts.append(month)
    if len(additional_values) >= 2:
        year_part = additional_values[1]
        generated_parts.append(f"20{year_part}" if len(year_part) == 2 else year[-2:])
    else:
        generated_parts.append(year[-2:])
    if len(additional_values) >= 3:
        generated_parts.append(additional_values[2])
    else:
        generated_parts.append(cvc)
    return "|".join(generated_parts)
