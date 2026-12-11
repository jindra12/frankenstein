#!/usr/bin/env python3
"""Protocol and status regressions for the read-only model monitor."""
import importlib.util
import json
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('model_status', Path(__file__).resolve().parents[1]/'scripts/model-status.py')
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)


class ModelStatusTests(unittest.TestCase):
    def setUp(self):
        self.models = {'qwen4': {'id': 'qwen4', 'state': 'ready'}}
        self.requests, self.history = {}, {}

    def send(self, operation, records, now):
        data = {'operation': operation}
        data['requests' if operation == 'snapshot' else 'request'] = records
        monitor.consume_event({'type': 'inflight', 'data': json.dumps(data)}, self.models, self.requests, self.history, now)

    def request(self, id='request-1', count=0, age=1000000):
        return {'id': id, 'model': 'qwen4', 'elapsed_ms': age, 'resp_bytes': count,
                'req_headers': {'Authorization': 'NEVER_RETAIN_THIS'}, 'body': 'PRIVATE_PROMPT'}

    def rows(self, now, native=None):
        return monitor.summarize(self.models, self.requests, now, 120, 3, native)

    def test_existing_old_request_is_not_immediately_called_stalled(self):
        self.send('snapshot', [self.request()], 1000)
        self.assertEqual(self.rows(1003)[0]['condition'], 'waiting / quiet')

    def test_output_growth_is_streaming_and_sensitive_fields_are_discarded(self):
        self.send('snapshot', [self.request(count=40)], 1000)
        self.send('upsert', self.request(count=200), 1002)
        row = self.rows(1003)[0]
        self.assertEqual(row['condition'], 'streaming')
        self.assertEqual(row['response_bytes'], 200)
        saved = json.dumps([self.requests, self.history])
        for secret in ['NEVER_RETAIN_THIS', 'PRIVATE_PROMPT', 'request-1']:
            self.assertNotIn(secret, saved)

    def test_unchanged_counter_only_becomes_possible_stall_after_observation(self):
        self.send('snapshot', [self.request(count=100)], 1000)
        self.send('upsert', self.request(count=100), 1121)
        self.assertEqual(self.rows(1121)[0]['condition'], 'possibly stalled')
        self.send('upsert', self.request(count=101), 1122)
        self.assertEqual(self.rows(1123)[0]['condition'], 'low-byte activity')
        self.assertEqual(self.rows(1123)[0]['possibly_stalled_requests'], 0)

    def test_delete_removes_completed_request_without_clearing_another(self):
        self.send('snapshot', [self.request('a'), self.request('b')], 1000)
        self.send('delete', {'id': 'a'}, 1002)
        self.assertEqual(self.rows(1003)[0]['active_requests'], 1)
        self.send('snapshot', [], 1004)
        self.assertEqual(self.rows(1004)[0]['condition'], 'idle / ready')

    def test_loading_native_weights_overrides_process_ready(self):
        self.assertEqual(self.rows(1000, {'qwen4': 'loading'})[0]['condition'], 'loading')
        self.assertEqual(self.rows(1000, {'qwen4': 'vacant'})[0]['condition'], 'unloaded')

    def test_all_registered_models_are_reported(self):
        monitor.consume_event({'type': 'modelStatus', 'data': json.dumps([
            {'id': 'qwen4', 'name': 'Qwen', 'state': 'ready'},
            {'id': 'inkling', 'name': 'Inkling', 'state': 'starting'},
            {'id': 'specialist', 'name': 'Specialist', 'state': 'stopped'}])}, self.models, self.requests, self.history, 1000)
        rows = {r['id']: r for r in self.rows(1001)}
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows['inkling']['condition'], 'loading')
        self.assertEqual(rows['specialist']['condition'], 'inactive')

    def test_streaming_request_does_not_hide_another_possible_stall(self):
        self.send('snapshot', [self.request('old')], 1000)
        self.send('upsert', self.request('new'), 1120)
        self.send('upsert', self.request('new', count=500), 1121)
        row = self.rows(1122)[0]
        self.assertEqual(row['condition'], 'streaming')
        self.assertEqual(row['possibly_stalled_requests'], 1)

    def test_alias_request_is_attributed_to_its_runtime(self):
        self.models['qwen4']['aliases'] = ['qwen4-deep']
        request = self.request()
        request['model'] = 'qwen4-deep'
        self.send('snapshot', [request], 1000)
        self.assertEqual(self.rows(1001)[0]['active_requests'], 1)

    def test_tiny_heartbeat_is_not_reported_as_generation(self):
        self.send('snapshot', [self.request(count=40)], 1000)
        self.send('upsert', self.request(count=46), 1002)
        self.assertEqual(self.rows(1003)[0]['condition'], 'low-byte activity')

    def test_counter_reset_does_not_reuse_old_stall_timer(self):
        self.send('snapshot', [self.request(count=100)], 1000)
        self.send('upsert', self.request(count=0), 1200)
        self.assertEqual(self.rows(1201)[0]['condition'], 'waiting / quiet')


if __name__ == '__main__':
    unittest.main()
