"""验证离线备课授予的范围、教学权的边界和课程结束状态。"""
import json
from contextlib import redirect_stdout
from io import StringIO
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import 协作同步 as sync
import 发送闸门 as gate


class PreparationAuthority(unittest.TestCase):
    def test_permission(self):
        owner = {'holder': 'GPT', 'preparationDay': 3}
        with (patch.object(sync, 'git', return_value='synthetic-head'),
              patch.object(sync, 'lock_at', return_value=owner),
              patch.object(sync, 'mine', return_value=True),
              patch.object(sync, 'preparation_target', return_value=3)):
            self.assertEqual(gate.teaching_authority(True, 3)['端'], 'GPT')
            with self.assertRaises(SystemExit):
                gate.teaching_authority()
            with self.assertRaises(SystemExit):
                gate.teaching_authority(True, 4)
            del owner['preparationDay']
            self.assertEqual(gate.teaching_authority()['端'], 'GPT')
            with self.assertRaises(SystemExit):
                gate.teaching_authority(True, 4)

    def test_save_scope(self):
        day = '发送闸门/备课/第03天/'
        photos = '发送闸门/会话/草稿/第03天/放行配图/'
        sync.preparation_scope([day+'01-开场.md', day+'配图/讲解.png', photos+'1'*64+'.png'], 3)
        for item in ['发送闸门/备课/第04天/稿.md', '系统原件/学习记录/系统状态.json',
                     '发送闸门/会话/第03天.json', photos+'散图.png']:
            with self.subTest(item=item), self.assertRaises(RuntimeError):
                sync.preparation_scope([item], 3)

    def test_course_date(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(sync, 'ROOT', Path(directory)):
            state = Path(directory) / '系统原件/学习记录/系统状态.json'
            state.parent.mkdir(parents=True)
            for target, expected in [({'contentDay':'3'}, 3), ({'contentDay': None}, None), (None, None)]:
                state.write_text(json.dumps({'currentTask':target}), encoding='utf-8')
                self.assertEqual(sync.scheduled_content_day(), expected)
                if expected is None:
                    with self.assertRaises(RuntimeError):
                        sync.preparation_target()
                else:
                    self.assertEqual(sync.preparation_target(), expected)

    def test_next_action_only_after_teaching_release(self):
        with tempfile.TemporaryDirectory() as directory:
            pending = Path(directory) / 'pending'
            token = Path(directory) / 'token'
            for final_event, next_day in [({'actor':'GPT', 'nextPreparationDay':4}, 4),
                                          ({'actor':'GPT', 'preparationDay':4}, None)]:
                pending.touch()
                token.touch()
                output = StringIO()
                with (patch.object(sync, 'git', side_effect=['new', 'base']),
                      patch.object(sync, 'remote_head', return_value='base'),
                      patch.object(sync, 'push_and_readback'),
                      patch.object(sync, 'lock_at', return_value={'history':[final_event]}),
                      patch.object(sync, 'PENDING_SAVE', pending), patch.object(sync, 'SESSION_FILE', token),
                      redirect_stdout(output)):
                    sync.publish_save({'commit':'new', 'base':'base', 'checks':5, 'release':True})
                result = json.loads(output.getvalue())
                self.assertEqual(result.get('nextPreparationDay'), next_day)
                self.assertEqual(result.get('nextPreparationCommand'),
                                 'python3 -B 协作同步.py start --actor GPT --备课 4' if next_day else None)
                self.assertFalse(pending.exists())
                self.assertFalse(token.exists())


if __name__ == '__main__':
    unittest.main()
