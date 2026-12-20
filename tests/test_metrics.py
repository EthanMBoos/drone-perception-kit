import numpy as np

from perception_kit.train.metrics import confusion, iou, merge


def test_iou_of_a_perfect_and_a_half_right_prediction():
    truth = np.array([0, 0, 1, 1, 255])
    assert iou(confusion(truth, truth.clip(0, 1), 2)).tolist() == [1, 1]
    cm = confusion(truth, np.array([0, 1, 1, 1, 0]), 2)
    assert cm.tolist() == [[1, 1], [0, 2]]
    assert np.allclose(iou(cm), [1 / 2, 2 / 3])


def test_merge_adds_the_fine_classes():
    cm = np.array([[5, 1, 0], [2, 3, 0], [0, 0, 4]])
    assert merge(cm, np.array([0, 0, 1]), 2).tolist() == [[11, 0], [0, 4]]
