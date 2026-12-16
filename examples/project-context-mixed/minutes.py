import json


def report(seconds):
    return {"minutes": (seconds + 59) // 60}


if __name__ == "__main__":
    print(json.dumps(report(61)))
