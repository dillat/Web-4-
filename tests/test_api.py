import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import app
class ApiTests(unittest.TestCase):
    def test_stub(self):
        r=TestClient(app).post('/extract',json={'text':'Мука','model':'stub'}); self.assertEqual(r.status_code,200); self.assertEqual(r.json()['entities'],[])
    def test_errors(self):
        c=TestClient(app)
        for text,code in [(' ','empty_text'),('а'*5001,'text_too_long'),('hello','unsupported_language')]:
            r=c.post('/extract',json={'text':text}); self.assertEqual(r.status_code,400); self.assertEqual(r.json()['error'],code)
        self.assertEqual(c.post('/extract',json={}).status_code,400)
    def test_missing(self):
        with patch('api.model_registry.registry.status',return_value={'rubert':False}):
            self.assertEqual(TestClient(app).post('/extract',json={'text':'Мука','model':'rubert'}).status_code,503)
