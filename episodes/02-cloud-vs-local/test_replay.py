"""Exercise the optional replay client without a connection or real credential."""
import io
import json
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
import run_cloud as c


def response(content, finish='stop'):
    record = {'choices':[dict(message=dict(content=content),finish_reason=finish)],
              'usage':dict(prompt_tokens=12,completion_tokens=20,cost=0)}
    return io.BytesIO(json.dumps(record).encode())


class ReplayClient(TestCase):
    def test_single_user_prompt(self):
        with patch.object(c,'urlopen',return_value=response('C')) as send:
            result = c.invoke('Question','test-only')
        req = send.call_args.args[0]
        self.assertEqual(req.full_url,c.API)
        self.assertEqual(json.loads(req.data),{
            'model':c.MODEL,'messages':[{'role':'user','content':'Question'}],
            'temperature':0, 'max_tokens':2048})
        self.assertEqual(result['raw'],'C')
        self.assertEqual(result['output'],20)

    def test_no_retry_on_empty_final_text(self):
        with patch.object(c,'urlopen',return_value=response(None,'length')) as send:
            result = c.invoke('Q','test-only')
        self.assertEqual(result['raw'],'')
        self.assertEqual(result['finish'],'length')
        send.assert_called_once()

    def test_429_backs_off(self):
        err = HTTPError(c.API,429,'busy',{'Retry-After':'75'},None)
        with patch.object(c,'urlopen',side_effect=[err,response('B')]), patch.object(c.time,'sleep') as wait:
            self.assertEqual(c.invoke('Q','test-only')['raw'],'B')
            wait.assert_called_once_with(75)

    def test_other_errors_are_fatal(self):
        with patch.object(c,'urlopen',side_effect=HTTPError(c.API,403,'denied',{},None)) as send:
            with self.assertRaises(HTTPError):
                c.invoke('Q','test-only')
        send.assert_called_once()
