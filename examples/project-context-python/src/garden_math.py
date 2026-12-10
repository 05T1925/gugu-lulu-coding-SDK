def bed_area(width, length):
    if width < 0 or length < 0:
        raise ValueError("dimensions must be non-negative")
    return width * length
