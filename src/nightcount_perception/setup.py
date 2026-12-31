from setuptools import find_packages, setup

package_name = 'nightcount_perception'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='muhammeteminayhan',
    maintainer_email='aemin8343@gmail.com',
    description='ArUco and QR detection, transform to the map frame, and deduplication.',
    license='MIT',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'label_detector = nightcount_perception.label_detector:main',
        ],
    },
)
