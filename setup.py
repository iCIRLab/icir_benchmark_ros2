import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'icir_benchmark'

setup(
    name=package_name,
    version='0.0.1',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='gogochang',
    maintainer_email='TODO@example.com',
    description='iCIR ROS 2 연구용 benchmark',
    license='MIT',
    entry_points={
        'console_scripts': [
            'cleanroom_trial_recorder = icir_benchmark.cleanroom_gas.recorder:main',
            'cleanroom_campaign = icir_benchmark.cleanroom_gas.campaign:main',
            'cleanroom_evaluate = icir_benchmark.cleanroom_gas.evaluate:main',
        ],
    },
)
