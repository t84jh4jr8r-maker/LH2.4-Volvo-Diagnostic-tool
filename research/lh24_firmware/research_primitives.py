"""Small reusable mathematical subset of R6. Not an MCS-51 emulator."""
from itertools import product


def known_bits(values, width=8):
    """Return (width, mask, value); mask bit 1 denotes a known bit."""
    if width < 1:
        raise ValueError('invalid width')
    values = iter(values)
    mask = (1 << width) - 1
    first = next(values) & mask
    for value in values:
        mask &= ~(first ^ value)
    return width, mask, first & mask


def join(left, right):
    if left[0] != right[0]:
        raise ValueError('width mismatch')
    width, lm, lv = left
    _, rm, rv = right
    mask = lm & rm & ~(lv ^ rv)
    return width, mask, lv & mask


def concrete_values(domain):
    width, mask, value = domain
    if not 1 <= width <= 16 or mask >> width or mask < 0 or value < 0 or value & ~mask:
        raise ValueError('invalid domain')
    result = [value]
    for bit in range(width):
        if not mask & (1 << bit):
            result += [item | (1 << bit) for item in result]
    return tuple(result)


def arithmetic8(a, b, carry=0, subtract=False):
    """Concrete 8-bit addition/subtraction; subtraction carry is borrow."""
    if not (0 <= a <= 255 and 0 <= b <= 255 and carry in (0, 1)):
        raise ValueError('invalid byte or carry')
    signed = lambda x: x if x < 128 else x - 256
    q = a - b - carry if subtract else a + b + carry
    lo = (a & 15) - (b & 15) - carry if subtract else (a & 15) + (b & 15) + carry
    sq = signed(a) - signed(b) - carry if subtract else signed(a) + signed(b) + carry
    return q & 255, int(q < 0 if subtract else q > 255), int(lo < 0 if subtract else lo > 15), int(not -128 <= sq <= 127)


def register_address(psw, register):
    if not 0 <= psw <= 255 or not 0 <= register <= 7:
        raise ValueError('invalid bank/register')
    return (psw & 0x18) + register


def may_alias_store(memory, addresses, values):
    """Finite-set weak update for a single write to an uncertain address.

    Memory stores byte domains as frozensets; absent address means all bytes.
    A singleton address permits a strong update. No hardware side effects.
    """
    addresses, values = frozenset(addresses), frozenset(values)
    if not addresses or not values or any(not 0 <= x <= 255 for x in values):
        raise ValueError('empty or invalid domain')
    top = frozenset(range(256))
    result = dict(memory)
    for address in addresses:
        updated = values if len(addresses) == 1 else result.get(address, top) | values
        if updated == top:
            result.pop(address, None)
        else:
            result[address] = updated
    return result


def push_addresses(sp, depth):
    """Logical byte addresses for consecutive pushes, without pops or IRQ."""
    if not 0 <= sp <= 255 or depth < 0:
        raise ValueError('invalid stack arguments')
    return tuple((sp + offset) & 255 for offset in range(1, depth + 1))


def self_test():
    cases = 0
    for subtract, a, b, carry in product((False, True), range(256), range(256), (0, 1)):
        result, cy, ac, ov = arithmetic8(a, b, carry, subtract)
        q = a - b - carry if subtract else a + b + carry
        low = (a & 15) - (b & 15) - carry if subtract else (a & 15) + (b & 15) + carry
        expected_ov = bool((a ^ b) & (a ^ result) & 128) if subtract else bool((~(a ^ b)) & (a ^ result) & 128)
        if (result, cy, ac, ov) != (q % 256, int(q < 0 or q > 255), int(low < 0 or low > 15), int(expected_ov)):
            raise AssertionError((subtract, a, b, carry))
        cases += 1
    if join(known_bits([0xA0]), known_bits([0xA1])) != (8, 254, 160):
        raise AssertionError('join')
    if set(concrete_values(known_bits([0xA0, 0xA1]))) != {0xA0, 0xA1}:
        raise AssertionError('concretization')
    if [register_address(0x18, i) for i in range(8)] != list(range(24, 32)):
        raise AssertionError('bank mapping')
    if may_alias_store({1: frozenset([3])}, [1, 2], [7]) != {1: frozenset([3, 7])}:
        raise AssertionError('weak update')
    if may_alias_store({}, [1], [7]) != {1: frozenset([7])}:
        raise AssertionError('strong update')
    stack = push_addresses(0xDC, 256)
    if stack[34] != 0xFF or stack[35] != 0 or stack.index(0xD5) + 1 != 249:
        raise AssertionError('stack wrap')
    print('PASS:', cases, 'concrete arithmetic cases and six focused model checks')


if __name__ == '__main__':
    self_test()
