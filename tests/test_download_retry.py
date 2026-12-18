import queue
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import media_pipeline as media


class DownloadRetryTests(unittest.TestCase):
    info={'id':'BaW_jenozKc','url':'https://www.youtube.com/watch?v=BaW_jenozKc'}

    def test_403_reextracts_once_with_format_check_and_preserves_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            def command(args,*rest):
                if '--check-formats' not in args:
                    raise RuntimeError('HTTP Error 403: Forbidden')
                (Path(folder)/'downloads'/self.info['id']/'audio.webm').write_bytes(b'audio')
                return ''
            with patch.object(media,'command',side_effect=command) as run,patch.object(media,'tool',return_value='tool'):
                events=queue.Queue()
                path=media.download_youtube(folder,self.info,events)
                self.assertEqual(run.call_count,2)
                self.assertIn('--no-continue',run.call_args.args[0])
                self.assertTrue(path.is_file())
                media.download_youtube(folder,self.info,events)
                self.assertEqual(run.call_count,2)

    def test_repeated_403_stops_and_records_download_stage(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(media,'tool',return_value='tool'),patch.object(media,'command',side_effect=RuntimeError('HTTP Error 403: Forbidden')) as run:
            with self.assertRaisesRegex(RuntimeError,'尚未送往 Groq'):
                media.download_youtube(folder,self.info,queue.Queue())
            self.assertEqual(run.call_count,2)
            self.assertTrue((Path(folder)/'downloads'/self.info['id']/'download_error.json').is_file())
            self.assertFalse((Path(folder)/'downloads'/self.info['id']/'source.json').exists())

    def test_non_403_and_cancel_are_not_retried(self):
        for error in (RuntimeError('HTTP Error 404'),media.Cancelled('cancel')):
            with tempfile.TemporaryDirectory() as folder,patch.object(media,'tool',return_value='tool'),patch.object(media,'command',side_effect=error) as run:
                with self.assertRaises(type(error)):
                    media.download_youtube(folder,self.info,queue.Queue())
                self.assertEqual(run.call_count,1)
