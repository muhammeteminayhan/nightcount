"""
Count each pallet once, however many frames and passes saw its label (CLAUDE.md, hard problem 1).

A QR label holds only its SKU, so two sightings are the same pallet when they read the same
value and lie close together in the map frame. Sightings of one value are clustered greedily:
each joins the nearest cluster whose centre is within `tolerance`, or starts a new one; then
clusters whose centres are within `tolerance` of each other merge, until none are. The
tolerance trades two errors. Too small, and one pallet seen from two passes, which localization
puts a few centimetres apart, counts twice. Too large, and two pallets of one SKU side by side
(0.87 m apart in this layout) count once. Location markers are clustered the same way.
"""
from dataclasses import dataclass, field
import math

TOLERANCE = 0.3   # m


@dataclass
class Cluster:
    value: str
    members: list = field(default_factory=list)   # sightings: dicts with 'map': [x, y, z]
    _sum: list = field(default_factory=lambda: [0.0, 0.0, 0.0])

    def add(self, sighting):
        self.members.append(sighting)
        self._sum = [s + v for s, v in zip(self._sum, sighting['map'])]

    @property
    def centre(self):
        return tuple(s / len(self.members) for s in self._sum)

    @property
    def best(self):
        """Return the sighting with the highest score: the one to show as evidence."""
        return max(self.members, key=lambda m: m['score'])


def cluster(sightings, tolerance=TOLERANCE):
    """Clusters of sightings that read one value; a sighting without 'map' is left out."""
    by_value = {}
    for sighting in sightings:
        if sighting.get('map') is None:
            continue
        clusters = by_value.setdefault(sighting['value'], [])
        near = [c for c in clusters if math.dist(c.centre, sighting['map']) <= tolerance]
        if near:
            min(near, key=lambda c: math.dist(c.centre, sighting['map'])).add(sighting)
        else:
            clusters.append(Cluster(sighting['value']))
            clusters[-1].add(sighting)
    for clusters in by_value.values():
        while _merge_one(clusters, tolerance):
            pass
    return [c for clusters in by_value.values() for c in clusters]


def _merge_one(clusters, tolerance):
    for i, a in enumerate(clusters):
        for j in range(i + 1, len(clusters)):
            if math.dist(a.centre, clusters[j].centre) <= tolerance:
                for sighting in clusters.pop(j).members:
                    a.add(sighting)
                return True
    return False
