"""Run: python -m unittest discover -s tests -p test_demo_session.py"""
import copy
import json
import unittest
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8-sig'))


DESCRIPTOR = Draft202012Validator(load('schemas/demo-session-descriptor.schema.json'))
TICKET = Draft202012Validator(load('schemas/demo-session-ticket.schema.json'))
DEVICE = Draft202012Validator(load('schemas/demo-device-address.schema.json'))
INPUT = Draft202012Validator(load('schemas/demo-input.schema.json'))
FIXTURES = load('fixtures/sample-demo-session.json')


class DescriptorTests(unittest.TestCase):
    def test_valid(self):
        Draft202012Validator.check_schema(DESCRIPTOR.schema)
        DESCRIPTOR.validate(FIXTURES['descriptor_volley'])
        DESCRIPTOR.validate(FIXTURES['descriptor_trex'])
        DESCRIPTOR.validate(FIXTURES['descriptor_boxing'])
        DESCRIPTOR.validate(FIXTURES['descriptor_fire'])
        DESCRIPTOR.validate(FIXTURES['descriptor_stream_only'])

    def test_defaults_and_when_reference_declared_values(self):
        for key in ('descriptor_volley', 'descriptor_trex', 'descriptor_boxing'):
            options = {o['id']: o for o in FIXTURES[key]['options']}
            for option in options.values():
                self.assertIn(option['default'], [v['value'] for v in option['values']])
                for ref, values in option.get('when', {}).items():
                    declared = [v['value'] for v in options[ref]['values']]
                    self.assertTrue(set(values) <= set(declared))

    def test_rejects(self):
        base = FIXTURES['descriptor_volley']
        for changes in [dict(demo_id='Volley'), dict(version=2), dict(package='jp.x'), dict(supports={}),
                        dict(title={'en': 'x'})]:
            with self.subTest(changes=changes):
                self.assertFalse(DESCRIPTOR.is_valid(dict(base, **changes)))
        bad = copy.deepcopy(base)
        bad['options'][0]['values'][0]['value'] = '../x'
        self.assertFalse(DESCRIPTOR.is_valid(bad))
        for scope in ('Device', 'hub', '', 1):
            bad = copy.deepcopy(base)
            bad['options'][0]['scope'] = scope
            with self.subTest(scope=scope):
                self.assertFalse(DESCRIPTOR.is_valid(bad))

    def test_haptics_delivery(self):
        self.assertEqual(FIXTURES['descriptor_fire']['haptics_delivery'], ['stream', 'fire'])
        # ticket_fire mixes a fire demo with a stream-only one (key present): the Hub may write fire.
        steps = {s['demo_id'] for s in FIXTURES['ticket_fire']['steps']}
        self.assertEqual(steps, {FIXTURES['descriptor_fire']['demo_id'], FIXTURES['descriptor_stream_only']['demo_id']})
        self.assertEqual(FIXTURES['descriptor_stream_only']['haptics_delivery'], ['stream'])
        for value in (['stream'], ['fire'], ['fire', 'stream']):
            DESCRIPTOR.validate(dict(FIXTURES['descriptor_trex'], haptics_delivery=value))
        for value in ([], ['clip'], ['fire', 'fire'], 'fire', [1]):
            with self.subTest(value=value):
                self.assertFalse(DESCRIPTOR.is_valid(dict(FIXTURES['descriptor_trex'], haptics_delivery=value)))

    def test_scope(self):
        scopes = {o['id']: o.get('scope', 'session') for o in FIXTURES['descriptor_boxing']['options']}
        self.assertEqual(scopes, {'round': 'session', 'haptics_db': 'device'})
        session = copy.deepcopy(FIXTURES['descriptor_volley'])
        session['options'][0]['scope'] = 'session'
        DESCRIPTOR.validate(session)


class TicketTests(unittest.TestCase):
    def test_valid(self):
        Draft202012Validator.check_schema(TICKET.schema)
        TICKET.validate(FIXTURES['ticket'])
        TICKET.validate(dict(FIXTURES['ticket'], hand_style='skin', recenter_ui=True))
        for volume in (0, 50, 60, 100):
            TICKET.validate(dict(FIXTURES['ticket'], narration_volume=volume))
        TICKET.validate(FIXTURES['ticket_fire'])
        TICKET.validate(dict(FIXTURES['ticket'], haptics_delivery='stream'))
        encoded = json.dumps(FIXTURES['ticket'], ensure_ascii=False).encode('utf-8')
        self.assertLessEqual(len(encoded), 16384)

    def test_rejects(self):
        base = FIXTURES['ticket']
        for changes in [dict(index=-1), dict(session_id='xyz'), dict(steps=[]), dict(extra=1),
                        dict(finish={'package': 'jp.hapbeat.demohub'}), dict(haptics_ui='false'), dict(hand_style='glove'), dict(recenter_ui='yes'),
                        dict(narration_volume=55), dict(narration_volume=110), dict(narration_volume=-10),
                        dict(narration_volume='50'), dict(narration_volume=50.5), dict(haptics_delivery='clip'),
                        dict(haptics_delivery=['fire']), dict(haptics_delivery=True)]:
            with self.subTest(changes=changes):
                self.assertFalse(TICKET.is_valid(dict(base, **changes)))
        for field, value in [('package', 'not a package'), ('activity', '../evil'), ('options', {'scene': 'Block'}),
                             ('demo_id', 'Volley'), ('retry', 'yes')]:
            bad = copy.deepcopy(base)
            bad['steps'][0][field] = value
            with self.subTest(field=field):
                self.assertFalse(TICKET.is_valid(bad))
        for field in base:
            value = copy.copy(base)
            del value[field]
            self.assertFalse(TICKET.is_valid(value), field)



class DeviceAddressTests(unittest.TestCase):
    def test_valid(self):
        Draft202012Validator.check_schema(DEVICE.schema)
        DEVICE.validate(FIXTURES['device_address'])
        DEVICE.validate({'version': 1, 'player': 3, 'group': -1})

    def test_rejects(self):
        base = FIXTURES['device_address']
        for changes in [dict(group=0), dict(group=100), dict(player=-2), dict(group='2'), dict(version=2), dict(extra=1)]:
            with self.subTest(changes=changes):
                self.assertFalse(DEVICE.is_valid(dict(base, **changes)))
        for field in base:
            value = dict(base)
            del value[field]
            self.assertFalse(DEVICE.is_valid(value), field)


class DemoInputTests(unittest.TestCase):
    def test_valid(self):
        Draft202012Validator.check_schema(INPUT.schema)
        INPUT.validate(FIXTURES['demo_input'])
        INPUT.validate({'version': 1, 'pause_gesture': True})

    def test_rejects(self):
        base = FIXTURES['demo_input']
        for changes in [dict(pause_gesture=0), dict(pause_gesture='false'), dict(pause_gesture=None), dict(version=2), dict(extra=1)]:
            with self.subTest(changes=changes):
                self.assertFalse(INPUT.is_valid(dict(base, **changes)))
        for field in base:
            value = dict(base)
            del value[field]
            self.assertFalse(INPUT.is_valid(value), field)


if __name__ == '__main__':
    unittest.main()
