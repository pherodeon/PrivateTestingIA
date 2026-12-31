import math


def min_detectable_r(n):
    """Correlacion minima detectable con potencia 80 % y significacion 5 %."""
    return (1.96 + 0.84) / math.sqrt(n)
