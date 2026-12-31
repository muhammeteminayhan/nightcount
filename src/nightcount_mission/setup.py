from glob import glob

from setuptools import find_packages, setup

package_name = 'nightcount_mission'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/config', glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='muhammeteminayhan',
    maintainer_email='aemin8343@gmail.com',
    description='Coverage route planner and mission executor for the nightly count.',
    license='MIT',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'tour = nightcount_mission.tour:main',
            'survey = nightcount_mission.survey:main',
            'coverage_report = nightcount_mission.view:main',
        ],
    },
)
