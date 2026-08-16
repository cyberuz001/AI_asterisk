import sys
from unittest.mock import MagicMock

class MockTeleBot:
    def __init__(self, token):
        self.token = token
    def message_handler(self, *args, **kwargs):
        def decorator(func):
            return func
        return decorator
    def reply_to(self, *args, **kwargs):
        pass

class MockTelebotModule:
    TeleBot = MockTeleBot

sys.modules['telebot'] = MockTelebotModule()
sys.modules['requests'] = MagicMock()

import bot

class MockUser:
    def __init__(self, uid):
        self.id = uid
class MockMessage:
    def __init__(self, uid):
        self.from_user = MockUser(uid)

mock_message_cloud = MockMessage(5775880996)
bot.cloud(mock_message_cloud)
assert bot.USER_MODE.get(5775880996) == True, "Failed to set cloud mode"

mock_message_local = MockMessage(646302987)
bot.local(mock_message_local)
assert bot.USER_MODE.get(646302987) == False, "Failed to set local mode"

print("Tests passed!")
