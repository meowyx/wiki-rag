"""Compatibility shim for ragas 0.4.3 + langchain-community 0.4.x.

Ragas 0.4.3 hard-imports `langchain_community.chat_models.vertexai.ChatVertexAI`,
a module that was removed in langchain-community 0.3+. Importing this module
installs a stub so `import ragas` succeeds. Remove once ragas releases a version
compatible with langchain-community 0.4+.
"""

import sys
import types

_stub = types.ModuleType("langchain_community.chat_models.vertexai")


class _ChatVertexAIStub:
    pass


setattr(_stub, "ChatVertexAI", _ChatVertexAIStub)
sys.modules["langchain_community.chat_models.vertexai"] = _stub
