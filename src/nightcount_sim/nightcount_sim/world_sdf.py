"""Write a Gazebo Fortress world (SDF) for a nightcount warehouse."""

HEADER = """<?xml version="1.0"?>
<!--
  GENERATED from config/warehouse_layout.yaml by nightcount_sim/generate.py.
  Do not edit by hand: change the layout and run
    scripts/shell.sh ros2 run nightcount_sim generate_warehouse
-->
<sdf version="1.8">
  <world name="{name}">
    <physics name="1ms" type="ignored">
      <max_step_size>0.001</max_step_size>
      <real_time_factor>1.0</real_time_factor>
    </physics>

    <plugin filename="ignition-gazebo-physics-system"
            name="ignition::gazebo::systems::Physics"/>
    <plugin filename="ignition-gazebo-user-commands-system"
            name="ignition::gazebo::systems::UserCommands"/>
    <plugin filename="ignition-gazebo-scene-broadcaster-system"
            name="ignition::gazebo::systems::SceneBroadcaster"/>
    <plugin filename="ignition-gazebo-sensors-system"
            name="ignition::gazebo::systems::Sensors">
      <render_engine>ogre2</render_engine>
    </plugin>
    <plugin filename="ignition-gazebo-imu-system"
            name="ignition::gazebo::systems::Imu"/>

    <light type="directional" name="sun">
      <cast_shadows>true</cast_shadows>
      <pose>0 0 10 0 0 0</pose>
      <diffuse>0.8 0.8 0.8 1</diffuse>
      <specular>0.2 0.2 0.2 1</specular>
      <direction>-0.5 0.1 -0.9</direction>
    </light>

    <model name="ground_plane">
      <static>true</static>
      <link name="link">
        <collision name="collision">
          <geometry><plane><normal>0 0 1</normal><size>100 100</size></plane></geometry>
        </collision>
        <visual name="visual">
          <geometry><plane><normal>0 0 1</normal><size>100 100</size></plane></geometry>
          <material><ambient>0.6 0.6 0.6 1</ambient><diffuse>0.6 0.6 0.6 1</diffuse></material>
        </visual>
      </link>
    </model>
"""

FOOTER = """  </world>
</sdf>
"""

COLORS = {
    'wall': '0.85 0.85 0.8 1',
    'upright': '0.1 0.25 0.6 1',   # blue frames and orange beams, as on most pallet racks
    'beam': '0.9 0.45 0.05 1',
}


def _num(value):
    return f'{value:.4f}'.rstrip('0').rstrip('.')


def _box(name, center, size, color):
    pose = ' '.join(_num(v) for v in center) + ' 0 0 0'
    geometry = f'<geometry><box><size>{" ".join(_num(v) for v in size)}</size></box></geometry>'
    return (f'        <collision name="{name}_c"><pose>{pose}</pose>{geometry}</collision>\n'
            f'        <visual name="{name}_v"><pose>{pose}</pose>{geometry}\n'
            f'          <material><ambient>{color}</ambient><diffuse>{color}</diffuse>'
            f'</material></visual>\n')


def _model(name, boxes):
    return (f'    <model name="{name}">\n      <static>true</static>\n'
            f'      <link name="link">\n{"".join(boxes)}      </link>\n    </model>\n')


def rack_boxes(rack, rack_spec):
    """Uprights at every bay boundary, front and back, and one beam pair per level per bay."""
    fp, u = rack.footprint, rack_spec['upright_size']
    h = rack_spec['height']
    beam_w, beam_h = rack_spec['beam_section']
    lines_y = (fp.y_min + u / 2, fp.y_max - u / 2)  # back and front upright centre lines
    boxes = []
    for i in range(rack_spec['bays'] + 1):
        x = fp.x_min + u / 2 + i * rack_spec['bay_pitch']
        for k, y in enumerate(lines_y):
            boxes.append(_box(f'upright_{i}_{k}', (x, y, h / 2), (u, u, h), COLORS['upright']))
    for i in range(rack_spec['bays']):
        x = fp.x_min + u / 2 + (i + 0.5) * rack_spec['bay_pitch']
        length = rack_spec['bay_pitch'] - u
        for level, top in enumerate(rack_spec['beam_heights'], start=2):
            for k, y in enumerate(lines_y):
                boxes.append(_box(f'beam_{i}_{level}_{k}', (x, y, top - beam_h / 2),
                                  (length, beam_w, beam_h), COLORS['beam']))
    return boxes


GENERATED_BY = """  GENERATED from config/warehouse_layout.yaml by nightcount_sim/generate.py.
  Do not edit by hand: change the layout and run
    scripts/shell.sh ros2 run nightcount_sim generate_warehouse
"""


def world_sdf(warehouse, name='warehouse', generated_by=None, scene='', extra=''):
    """
    Return the world as an SDF string: ground, walls and one static model per rack.

    generated_by replaces the comment that says how the file was made; scene (an SDF <scene>
    element) and extra (more models) are added to the world, for a scenario's world.
    """
    height = warehouse.layout['wall']['height']
    walls = [_box(f'wall_{i}', (*w.center, height / 2), (*w.size, height), COLORS['wall'])
             for i, w in enumerate(warehouse.walls)]
    header = HEADER.format(name=name)
    if generated_by is not None:
        header = header.replace(GENERATED_BY, generated_by)
    parts = [header, scene, _model('walls', walls)]
    for rack in warehouse.racks:
        parts.append(_model(f'rack_{rack.name}', rack_boxes(rack, warehouse.layout['rack'])))
    parts += [extra, FOOTER]
    return ''.join(parts)
