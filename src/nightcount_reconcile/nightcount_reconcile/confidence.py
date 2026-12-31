"""
How sure the robot is of a finding: values in [0, 1], chosen on the development nights only.

present(evidence): that a counted pallet stands where it was counted. It rests on how many
sightings the count has (a label in view is read in several frames as the robot passes) and on
how well their corners fit a square of the label's size: a false detection fits badly (the
false marker of Phase 4's run 2 fitted to 4.09 px, the real marker in the same frame to 0.10).
absent(seen): that a pallet standing in a covered slot would have been counted, from how often
coverage saw the slot (the fewest views over the location's covered slots).
A finding takes the lower value of what it rests on; below LOW it is marked low confidence.
The constants and why: docs/05-reconcile.md section 2.
"""
FULL_SIGHTINGS = 5     # sightings that make a count fully supported
GOOD_FIT_PX = 1.0      # median reprojection error up to which the corners fit
FULL_SEEN = 14         # views of a slot that make its emptiness fully supported
LOW = 0.5              # below this a finding is marked low confidence


def present(evidence):
    """Confidence that the counted pallet is there, from its evidence (night.evidence)."""
    support = min(1.0, evidence['sightings'] / FULL_SIGHTINGS)
    fit = min(1.0, GOOD_FIT_PX / max(evidence['reprojection_px'], 1e-9))
    return round(support * fit, 3)


def absent(seen):
    """Confidence that a pallet in a slot seen this often would have been counted."""
    return round(min(1.0, seen / FULL_SEEN), 3)
