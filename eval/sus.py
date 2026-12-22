import csv
import statistics
import sys


def sus_score(answers: list[int]) -> float:
    if len(answers) != 10 or not all(1 <= a <= 5 for a in answers):
        raise ValueError("SUS: потрібно 10 відповідей від 1 до 5")
    return 2.5 * sum(a - 1 if i % 2 == 0 else 5 - a for i, a in enumerate(answers))


def main(path: str) -> None:
    scores = []
    with open(path, encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            score = sus_score([int(row[f"q{i}"]) for i in range(1, 11)])
            scores.append(score)
            print(f"{row['respondent']}: {score:.1f}")
    print(f"SUS mean = {statistics.mean(scores):.1f}, n = {len(scores)}")


if __name__ == "__main__":
    main(sys.argv[1])
