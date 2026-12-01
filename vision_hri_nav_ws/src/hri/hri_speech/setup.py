import os
from glob import glob

from setuptools import find_packages, setup

package_name = 'hri_speech'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='V01D',
    maintainer_email='tu_correo@ejemplo.com',
    description='Reconocimiento (STT) y sintesis (TTS) de voz (HRI)',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'stt_node = hri_speech.stt_node:main',
            'tts_node = hri_speech.tts_node:main',
            'dialogo_milo = hri_speech.dialogo_milo:main',
            'timbre_node = hri_speech.timbre_node:main',
        ],
    },
)
