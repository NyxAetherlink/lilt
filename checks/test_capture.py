import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'app'))
from capture import inputs, target, InputError


def node(name, kind, serial, **volume):
    return {'type': 'PipeWire:Interface:Node', 'info': {
        'props': {'node.name': name, 'media.class': kind, 'object.serial': serial},
        'params': {'Props': [volume]}}}


def resolve(nodes, selected='', active='speaker', configured='mic'):
    metadata = {'type': 'PipeWire:Interface:Metadata', 'props': {'metadata.name': 'default'},
                'metadata': [{'subject': 0, 'key': key, 'value': {'name': value}}
                             for key, value in [('default.audio.source', active),
                                                ('default.configured.audio.source', configured)]]}
    with patch('capture.subprocess.check_output', return_value=json.dumps([metadata, *nodes])):
        return target(*inputs(), selected)


class Routing(unittest.TestCase):
    speaker = node('speaker', 'Audio/Sink', 1)
    mic = node('mic', 'Audio/Source', 2)
    usb = node('usb', 'Audio/Source', 3)

    def test_speaker_fallback_uses_configured_input(self):
        self.assertEqual(resolve([self.speaker, self.mic]), '2')

    def test_no_microphone(self):
        with self.assertRaisesRegex(InputError, 'No microphone'):
            resolve([self.speaker])

    def test_no_unrequested_input(self):
        with self.assertRaisesRegex(InputError, 'default microphone'):
            resolve([self.speaker, self.usb])

    def test_active_and_explicit_selection(self):
        self.assertEqual(resolve([self.mic, self.usb], active='usb'), '3')
        self.assertEqual(resolve([self.mic, self.usb], 'mic', active='usb'), '2')

    def test_reconnect_resolves_new_serial(self):
        with self.assertRaisesRegex(InputError, 'disconnected'):
            resolve([self.mic], 'usb')
        self.assertEqual(resolve([self.mic, node('usb', 'Audio/Source', 88)], 'usb'), '88')

    def test_mute_never_switches_to_another_mic(self):
        for props in [dict(mute=True), dict(channelVolumes=[0, 0])]:
            with self.assertRaisesRegex(InputError, 'muted'):
                resolve([self.mic, node('usb', 'Audio/Source', 3, **props)], active='usb')
