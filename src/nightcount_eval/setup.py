from setuptools import find_packages, setup

package_name = 'nightcount_eval'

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
    description='Scenario suite, ground truth comparison and precision/recall/F1 metrics.',
    license='MIT',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'generate_scenario = nightcount_eval.generate_scenario:main',
            'evaluate_perception = nightcount_eval.perception_eval:main',
            'score_reconcile = nightcount_eval.discrepancy_eval:main',
            'score_suite = nightcount_eval.suite_eval:main',
            'plot_suite = nightcount_eval.plots:main',
        ],
    },
)
