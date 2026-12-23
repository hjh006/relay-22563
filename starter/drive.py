"""One JSON document in, ordered trace out."""
import json
import sys

from engine import LeaseBook


def exercise(data):
    book = LeaseBook(data["parents"])
    trace = []
    for event in data["events"]:
        trace.append(book.step(event))
        if event[1] == "reopen":
            book = LeaseBook.load(json.loads(json.dumps(book.dump())))
    return trace


if __name__ == "__main__":
    print(json.dumps(exercise(json.load(sys.stdin)), ensure_ascii=False))
