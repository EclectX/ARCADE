# https://stackoverflow.com/questions/15733772/convert-float-number-to-string-with-engineering-notation-with-si-prefix-in-pyt


import math
import numpy as np


def scale(d: float) -> tuple[float, str]:

    inc_prefixes = ['k', 'M', 'G', 'T', 'P', 'E', 'Z', 'Y']
    dec_prefixes = ['m', 'u', 'n', 'p', 'f', 'a', 'z', 'y']

    if d == 0:
        return 0.0, ''

    degree = int(math.floor(math.log10(math.fabs(d)) / 3))

    prefix = ''

    if degree != 0:
        ds = degree / math.fabs(degree)
        if ds == 1:
            if degree - 1 < len(inc_prefixes):
                prefix = inc_prefixes[degree - 1]
            else:
                prefix = inc_prefixes[-1]
                degree = len(inc_prefixes)

        elif ds == -1:
            if -degree - 1 < len(dec_prefixes):
                prefix = dec_prefixes[-degree - 1]
            else:
                prefix = dec_prefixes[-1]
                degree = -len(dec_prefixes)

        scaled = round(float(d * math.pow(1000, -degree)), 8)
    
    else:
        scaled = d

    return scaled, prefix

def scale_array (arr: np.ndarray) -> tuple[np.ndarray, str]:
    inc_prefixes = ['k', 'M', 'G', 'T', 'P', 'E', 'Z', 'Y']
    dec_prefixes = ['m', 'u', 'n', 'p', 'f', 'a', 'z', 'y']

    if np.all(arr == 0):
        return arr, ''

    max_val = np.max(np.abs(arr))
    degree = int(math.floor(math.log10(max_val) / 3))

    prefix = ''

    if degree != 0:
        ds = degree / math.fabs(degree)
        if ds == 1:
            if degree - 1 < len(inc_prefixes):
                prefix = inc_prefixes[degree - 1]
            else:
                prefix = inc_prefixes[-1]
                degree = len(inc_prefixes)

        elif ds == -1:
            if -degree - 1 < len(dec_prefixes):
                prefix = dec_prefixes[-degree - 1]
            else:
                prefix = dec_prefixes[-1]
                degree = -len(dec_prefixes)

        scaled_arr = np.round(arr * np.power(1000, -degree), 8)
    
    else:
        scaled_arr = arr

    return scaled_arr, prefix

def si_str(d: float, sep: str = '') -> str:
    scaled, prefix = scale(d)
    return f"{scaled}{sep}{prefix}"


if __name__ == "__main__":
    import doctest
    doctest.testmod()
    print(scale(5e-10))
    print(si_str(5e-10))
    print(scale_array(np.array([0.001, 0.01, 0.1, 1, 10, 100])))