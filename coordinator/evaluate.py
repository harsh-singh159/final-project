"""Evaluate the model on a small, separate synthetic challenge set."""
import json
from .model import NoteModel, TRAIN

def main():
    model = NoteModel()
    training = json.loads(TRAIN.read_text())
    tests = json.loads(TRAIN.with_name("holdout.json").read_text())
    assert not {text.casefold() for _, notes in training.items() for text in notes} & {text.casefold() for text,_ in tests}
    print("Model:", model.version)
    print("Training notes:", sum(map(len,training.values())))
    correct=0
    for note, expected in tests:
        predicted, signal=model.suggest(note)
        correct += predicted == expected
        print(f"{'PASS' if predicted==expected else 'MISS':4} expected={expected:9} got={predicted:9} | {note} | {signal}")
    print(f"Exact label agreement: {correct}/{len(tests)}")
    print("Additional stress probes (separate from the nine cases above):")
    stress = json.loads(TRAIN.with_name("stress.json").read_text())
    assert {t.casefold() for t,_ in stress}.isdisjoint(
        {n.casefold() for notes in training.values() for n in notes} | {t.casefold() for t,_ in tests})
    for note, expected in stress:
        predicted, signal = model.suggest(note)
        print(f"{'PASS' if predicted==expected else 'MISS':4} expected={expected:9} got={predicted:9} | {note} | {signal}")
    print("Designed synthetic cases only; not an estimate of real-world accuracy.")

if __name__ == "__main__":
    main()
