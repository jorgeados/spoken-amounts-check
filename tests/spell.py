"""Say a number in words. The tests need it to write texts, and it shares no code with the reader."""

SMALL = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
         "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def whole(n: int, with_and: bool = False, hyphen: bool = False) -> str:
    """0 to 999,999. `with_and` gives "one hundred and five", `hyphen` gives "twenty-five"."""
    if n < 20:
        return SMALL[n]
    if n < 100:
        ones = "" if n % 10 == 0 else ("-" if hyphen else " ") + SMALL[n % 10]
        return TENS[n // 10] + ones
    if n < 1000:
        joint = " and " if with_and else " "
        return f"{SMALL[n // 100]} hundred" + (joint + whole(n % 100, with_and, hyphen) if n % 100 else "")
    return f"{whole(n // 1000, with_and, hyphen)} thousand" + (
        " " + whole(n % 1000, with_and, hyphen) if n % 1000 else "")


def decimal(text: str, **style: bool) -> str:
    """ "12.05" gives "twelve point zero five"."""
    before, _, after = text.partition(".")
    return f"{whole(int(before), **style)} point {' '.join(SMALL[int(digit)] for digit in after)}"
