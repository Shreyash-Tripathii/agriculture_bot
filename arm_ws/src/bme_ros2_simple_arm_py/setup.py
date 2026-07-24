from setuptools import find_packages, setup

package_name = 'bme_ros2_simple_arm_py'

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
    maintainer='Shreyash Tripathi',
    maintainer_email='shreyash5600@gmail.com',
    description='Python nodes for simulation of a robotic arm with Gazebo Harmonic and ROS Jazzy for BME MOGI ROS2 course',
    license='Apache License 2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'send_joint_angles = bme_ros2_simple_arm_py.send_joint_angles:main'
        ],
    },
)
