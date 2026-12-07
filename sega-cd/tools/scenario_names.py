"""Reviewed fixed-record name fields in the scenario data bank.

Names occupy the first 16 bytes; only the first 14 plus NUL are writable.
The last name byte and all following numeric fields remain untouched.
"""
# (first name, stride, number of records).
BLOCKS=[(0x2b1f6,26,100),(0x2d1f6,26,100),(0x2f1f6,26,100),
        (0x3149a,26,100),(0x3373e,26,100),
        (0x2cca0,22,12),(0x2ecb6,22,12),(0x30f9c,22,30),
        (0x331d2,22,30),(0x3548c,22,30)]

# A ruler's 338-byte starting household contains eight officers, five children
# and 20 bytes of other data. Officers and children have different strides.
HOUSEHOLDS = [(base + i*338) for base, count in (
    (0x2c758,4), (0x2e758,4), (0x30758,6), (0x329fc,6), (0x34ca0,6)
) for i in range(count)]
FAMILY_BLOCKS = [block for base in HOUSEHOLDS
                 for block in ((base,26,8), (base+208,22,5))]

# These six names were copied into campaign saves by earlier builds.
LEGACY_FAMILY_NAMES = (0x2cbb6, 0x2cc04, 0x2cc34, 0x2cc4a, 0x30df2, 0x351e8)

def valid_offset(offset):
    return any(start<=offset<start+stride*count and (offset-start)%stride==0
               for start,stride,count in BLOCKS + FAMILY_BLOCKS)

COUNTRY_BASES=(0x2c3bc,0x2e3bc,0x303bc,0x32660,0x34904)
def valid_country_offset(offset):
    return any(base<=offset<base+33*28 and (offset-base)%28==0 for base in COUNTRY_BASES)

PROVINCE_BASES=(0x49d0a,0x49f1a,0x4a12a)
def valid_province_offset(offset):
    return any(base<=offset<base+33*16 and (offset-base)%16==0 for base in PROVINCE_BASES)
