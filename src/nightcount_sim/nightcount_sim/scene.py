"""
Scenario contents of the warehouse world: location markers, pallets with QR labels, occluders.

Geometry, from the layout (config/warehouse_layout.yaml) and the constants below:
- The slots of a location split the clear span between two uprights evenly, west to east.
- Level 1 is the floor; level k >= 2 stands on the beam pair at beam_heights[k - 2].
- A pallet is a wooden base with a load on it; its front stands SETBACK behind the rack front,
  and its QR label sits in the middle of the load's front face.
- A location marker is a plate centred in its bay: for level 2 and up on the front face of the
  beam the level stands on; for the floor level standing on the floor at the rack front, its
  top at 0.105 m, below the LiDAR's scan plane (about 0.13 m). Its code is printed on the front
  only: the plate is a thin coded box in front of a blank one (a textured box shows its texture
  on every face, and the floor-level codes were read from behind, through the rack).
- An occluder, a stack of empty pallets left in the aisle, stands in front of a floor-level
  slot and hides that pallet's label from a camera in the aisle. It may also hide labels of
  the same bay from some viewpoints; it has no label of its own.
Labels face the aisle: each plate's +x axis points out of the rack (see labels.py).
"""
import math

PALLET = {'width': 0.8, 'depth': 1.0, 'base': 0.144, 'load': 0.8}
LOAD_INSET = 0.02            # the load is this much smaller than its base on every side
SETBACK = 0.03               # pallet front behind the rack front
MARKER_SIZE = 0.10           # location marker plate, quiet zone included
QR_SIZE = 0.15               # pallet label plate, quiet zone included
PLATE = 0.002                # label plate thickness
OCCLUDER = (1.2, 0.8, 1.0)   # x, y, z [m]: seven empty 1.2 x 0.8 m pallets, stacked
OCCLUDER_GAP = 0.05          # between the rack front and the occluder
COLORS = {'base': '0.55 0.4 0.25 1', 'load': '0.75 0.62 0.45 1', 'occluder': '0.5 0.36 0.22 1',
          'blocker': '0.85 0.6 0.1 1', 'plate_back': '0.8 0.8 0.8 1'}
# A forklift with its load parked across an aisle, in front of a bay: length along the aisle,
# the gap it leaves to each rack front (less than the robot's 0.24 m radius), and its height.
BLOCKER = {'length': 1.2, 'gap': 0.1, 'height': 2.2}   # [m]
# Labels must render brighter than what surrounds them, or ArUco's adaptive threshold splits
# the white quiet zone and rejects the marker. Lit by the sun alone, a white label facing the
# aisle rendered at 170 of 255 against a 218 background and was rejected; with this ambient
# light it was detected.
LIGHTING = """    <scene>
      <ambient>0.7 0.7 0.7 1</ambient>
      <background>0.3 0.3 0.3 1</background>
    </scene>
"""


def _num(value):
    return f'{value:.4f}'.rstrip('0').rstrip('.')


def _box(name, pose, size, color=None, texture=None, collision=True):
    """SDF for one box: pose (x, y, z, yaw), size (x, y, z), a color or a texture file."""
    pose = ' '.join(_num(v) for v in pose[:3]) + f' 0 0 {_num(pose[3])}'
    geometry = f'<geometry><box><size>{" ".join(_num(v) for v in size)}</size></box></geometry>'
    if texture:
        material = ('<material><ambient>1 1 1 1</ambient><diffuse>1 1 1 1</diffuse>'
                    '<specular>0 0 0 1</specular><pbr><metal>'
                    f'<albedo_map>{texture}</albedo_map><metalness>0</metalness>'
                    '<roughness>1</roughness></metal></pbr></material>')
    else:
        material = f'<material><ambient>{color}</ambient><diffuse>{color}</diffuse></material>'
    sdf = (f'        <visual name="{name}_v"><pose>{pose}</pose>{geometry}\n'
           f'          {material}</visual>\n')
    if collision:
        sdf = (f'        <collision name="{name}_c"><pose>{pose}</pose>{geometry}'
               '</collision>\n' + sdf)
    return sdf


def _model(name, boxes):
    return (f'    <model name="{name}">\n      <static>true</static>\n'
            f'      <link name="link">\n{"".join(boxes)}      </link>\n    </model>\n')


class Geometry:
    """Where locations, slots and labels are, for one warehouse."""

    def __init__(self, warehouse):
        self.rack = warehouse.layout['rack']
        self.racks = {r.name: r for r in warehouse.racks}

    def frame(self, rack_name):
        """Return (rack, y of its front, normal: +1 or -1 in y, towards the aisle)."""
        rack = self.racks[rack_name]
        if rack.facing == 'north':
            return rack, rack.footprint.y_max, 1.0
        return rack, rack.footprint.y_min, -1.0

    def slot_x(self, rack_name, bay, slot):
        pitch, upright = self.rack['bay_pitch'], self.rack['upright_size']
        start = self.racks[rack_name].footprint.x_min + (bay - 1) * pitch + upright
        return start + (slot - 0.5) * (pitch - upright) / self.rack['slots']

    def support_z(self, level):
        return 0.0 if level == 1 else self.rack['beam_heights'][level - 2]

    def marker_pose(self, loc):
        """Centre and yaw of a location's marker plate."""
        _, front, n = self.frame(loc.rack)
        x = self.slot_x(loc.rack, loc.bay, (self.rack['slots'] + 1) / 2)  # middle of the bay
        if loc.level == 1:
            y, z = front - n * PLATE / 2, 0.005 + MARKER_SIZE / 2
        else:
            beam_w, beam_h = self.rack['beam_section']
            face = front - n * (self.rack['upright_size'] - beam_w) / 2
            y, z = face + n * PLATE / 2, self.support_z(loc.level) - beam_h / 2
        return x, y, z, n * math.pi / 2

    def pallet_boxes(self, rack_name, bay, level, slot):
        """Return (base pose, label pose) of a pallet; poses are (x, y, z, yaw)."""
        _, front, n = self.frame(rack_name)
        x, z0 = self.slot_x(rack_name, bay, slot), self.support_z(level)
        y = front - n * (SETBACK + PALLET['depth'] / 2)
        label_y = front - n * (SETBACK + LOAD_INSET) + n * PLATE / 2
        label_z = z0 + PALLET['base'] + PALLET['load'] / 2
        return (x, y, z0, n * math.pi / 2), (x, label_y, label_z, n * math.pi / 2)

    def occluder_pose(self, rack_name, bay, slot):
        _, front, n = self.frame(rack_name)
        return (self.slot_x(rack_name, bay, slot), front + n * (OCCLUDER_GAP + OCCLUDER[1] / 2),
                OCCLUDER[2] / 2, 0.0)


def scene_sdf(warehouse, locations, pallets, hidden, blockers=()):
    """
    Return (models SDF, poses for the ground truth, textures {path: ('aruco', id) | ('qr', sku)}).

    locations: objects with address, rack, bay, level, marker_id; pallets: objects with
    pallet_id, address, slot, sku; hidden: (address, slot) pairs to stand an occluder in front
    of; blockers: dicts with name, aisle (1-based, from the south) and bay, each a forklift
    parked across that aisle in front of that bay. Poses are label centres (x, y, z) and the
    direction a label faces (yaw). Without blockers the output is what it was before blockers
    existed, so that earlier scenarios regenerate byte for byte.
    """
    g = Geometry(warehouse)
    by_address = {loc.address: loc for loc in locations}
    textures, poses = {}, {'markers': {}, 'pallets': {}, 'occluders': []}
    markers = []
    for loc in locations:
        pose = g.marker_pose(loc)
        texture = f'textures/marker_{loc.marker_id:03d}.png'
        textures[texture] = ('aruco', loc.marker_id)
        x, y, z, yaw = pose
        n, half = g.frame(loc.rack)[2], PLATE / 2   # the front half carries the code
        size = (half, MARKER_SIZE, MARKER_SIZE)
        markers.append(_box(f'marker_{loc.address}_code', (x, y + n * half / 2, z, yaw), size,
                            texture=texture, collision=False))
        markers.append(_box(f'marker_{loc.address}_back', (x, y - n * half / 2, z, yaw), size,
                            color=COLORS['plate_back'], collision=False))
        poses['markers'][loc.address] = tuple(round(v, 4) for v in pose)
    models = [_model('location_markers', markers)]
    w, d, base, load = PALLET['width'], PALLET['depth'], PALLET['base'], PALLET['load']
    for p in sorted(pallets, key=lambda p: p.pallet_id):
        loc = by_address[p.address]
        (x, y, z0, _), label = g.pallet_boxes(loc.rack, loc.bay, loc.level, p.slot)
        texture = f'textures/sku_{p.sku}.png'
        textures[texture] = ('qr', p.sku)
        models.append(_model(f'pallet_{p.pallet_id}', [
            _box('base', (x, y, z0 + base / 2, 0.0), (w, d, base), color=COLORS['base']),
            _box('load', (x, y, z0 + base + load / 2, 0.0),
                 (w - 2 * LOAD_INSET, d - 2 * LOAD_INSET, load), color=COLORS['load']),
            _box('label', label, (PLATE, QR_SIZE, QR_SIZE), texture=texture, collision=False)]))
        poses['pallets'][p.pallet_id] = tuple(round(v, 4) for v in label)
    for i, (address, slot) in enumerate(sorted(hidden), start=1):
        loc = by_address[address]
        pose = g.occluder_pose(loc.rack, loc.bay, slot)
        stack = _box('stack', pose, OCCLUDER, color=COLORS['occluder'])
        models.append(_model(f'occluder_O{i}', [stack]))
        poses['occluders'].append((f'O{i}', address, slot,
                                   *(round(v, 4) for v in pose[:3]), *OCCLUDER))
    if blockers:
        poses['blockers'] = []
    for b in blockers:
        aisle = warehouse.aisles[b['aisle'] - 1]
        x = g.slot_x(warehouse.racks[0].name, b['bay'], (g.rack['slots'] + 1) / 2)
        size = (BLOCKER['length'], aisle.y_max - aisle.y_min - 2 * BLOCKER['gap'],
                BLOCKER['height'])
        pose = (x, (aisle.y_min + aisle.y_max) / 2, size[2] / 2, 0.0)
        models.append(_model(f"blocker_{b['name']}",
                             [_box('body', pose, size, color=COLORS['blocker'])]))
        poses['blockers'].append({'name': b['name'], 'aisle': b['aisle'], 'bay': b['bay'],
                                  'centre': [round(v, 4) for v in pose[:3]],
                                  'size': [round(v, 4) for v in size]})
    return ''.join(models), poses, dict(sorted(textures.items()))
