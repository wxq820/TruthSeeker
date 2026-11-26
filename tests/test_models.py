"""领域模型单元测试"""



from backend.core.models import (
    AgentTurn,
    DebateTask,
    InterventionInfo,
    ModelSpec,
    SpeechRecord,
    ToolCallRecord,
)
from backend.utils.state_enum import InterventionAction, ModelStatus, RoleType, TaskStatus


class TestModelSpec:
    """模型规格测试"""

    def test_create_model_spec(self):
        """测试创建模型规格"""
        spec = ModelSpec(
            model_id="gpt-4",
            model_name="GPT-4",
            vendor="openai",
            temperature=0.7
        )
        assert spec.model_id == "gpt-4"
        assert spec.vendor == "openai"

    def test_model_spec_to_dict(self):
        """测试模型规格转字典"""
        spec = ModelSpec(
            model_id="gpt-4",
            model_name="GPT-4",
            vendor="openai"
        )
        d = spec.to_dict()
        assert d['model_id'] == "gpt-4"
        assert isinstance(d, dict)

    def test_model_spec_from_dict(self):
        """测试从字典构造模型规格"""
        data = {
            'model_id': 'gpt-4',
            'model_name': 'GPT-4',
            'vendor': 'openai',
            'temperature': 0.8
        }
        spec = ModelSpec.from_dict(data)
        assert spec.model_id == 'gpt-4'
        assert spec.temperature == 0.8


class TestSpeechRecord:
    """发言记录测试"""

    def test_create_speech_record(self):
        """测试创建发言记录"""
        speech = SpeechRecord(
            model_id="gpt-4",
            model_name="GPT-4",
            role=RoleType.INITIATOR,
            round_number=1,
            content="这是立论者的观点"
        )
        assert speech.model_id == "gpt-4"
        assert speech.role == RoleType.INITIATOR
        assert speech.round_number == 1

    def test_speech_record_to_dict(self):
        """测试发言记录转字典"""
        speech = SpeechRecord(
            model_id="gpt-4",
            model_name="GPT-4",
            role=RoleType.EVOLVER,
            round_number=1,
            content="进化观点",
            tokens_used=150
        )
        d = speech.to_dict()
        assert d['model_id'] == "gpt-4"
        assert d['role'] == 'evolver'
        assert d['tokens_used'] == 150
        assert isinstance(d['timestamp'], str)

    def test_speech_record_from_dict(self):
        """测试从字典构造发言记录"""
        data = {
            'model_id': 'claude-3',
            'model_name': 'Claude 3',
            'role': 'validator',
            'round_number': 2,
            'content': '终审意见',
            'tokens_used': 200,
            'status': 'SUCCESS'
        }
        speech = SpeechRecord.from_dict(data)
        assert speech.model_id == 'claude-3'
        assert speech.role == RoleType.VALIDATOR
        assert speech.status == ModelStatus.SUCCESS


class TestInterventionInfo:
    """干预信息测试"""

    def test_create_intervention(self):
        """测试创建干预信息"""
        intervention = InterventionInfo(
            action=InterventionAction.MODIFY,
            content="用户补充意见"
        )
        assert intervention.action == InterventionAction.MODIFY
        assert intervention.content == "用户补充意见"

    def test_intervention_to_dict(self):
        """测试干预信息转字典"""
        intervention = InterventionInfo(
            action=InterventionAction.CONTINUE
        )
        d = intervention.to_dict()
        assert d['action'] == 'CONTINUE'
        assert isinstance(d['timestamp'], str)

    def test_intervention_from_dict(self):
        """测试从字典构造干预信息"""
        data = {
            'action': 'STOP',
            'content': '手动停止'
        }
        intervention = InterventionInfo.from_dict(data)
        assert intervention.action == InterventionAction.STOP


class TestToolCallRecord:
    """工具调用记录测试"""

    def test_create_tool_call(self):
        """测试创建工具调用记录"""
        tool_call = ToolCallRecord(
            tool_name="web_search",
            arguments={"query": "Python 最佳实践"}
        )
        assert tool_call.tool_name == "web_search"
        assert tool_call.arguments["query"] == "Python 最佳实践"

    def test_tool_call_to_dict(self):
        """测试工具调用转字典"""
        tool_call = ToolCallRecord(
            tool_name="calculator",
            arguments={"operation": "add", "a": 1, "b": 2},
            result="3",
            is_error=False
        )
        d = tool_call.to_dict()
        assert d['tool_name'] == "calculator"
        assert d['result'] == "3"

    def test_tool_call_from_dict(self):
        """测试从字典构造工具调用"""
        data = {
            'tool_name': 'retrieval',
            'arguments': {'query': 'test'},
            'result': 'found something',
            'is_error': False
        }
        tool_call = ToolCallRecord.from_dict(data)
        assert tool_call.tool_name == 'retrieval'


class TestDebateTask:
    """辩论任务测试"""

    def test_create_debate_task(self):
        """测试创建辩论任务"""
        task = DebateTask(
            task_id="task001",
            title="Python vs Rust",
            requirement="比较两种语言的优缺点",
            state="INIT",
            target_rounds=3,
            model_ids=["gpt-4", "claude-3"]
        )
        assert task.task_id == "task001"
        assert task.target_rounds == 3
        assert len(task.model_ids) == 2
        assert len(task.speeches) == 0

    def test_add_speech_to_task(self):
        """测试添加发言到任务"""
        task = DebateTask(
            task_id="task001",
            title="Test",
            requirement="test",
            state="INIT",
            target_rounds=1,
            model_ids=["gpt-4"]
        )

        speech = SpeechRecord(
            model_id="gpt-4",
            model_name="GPT-4",
            role=RoleType.INITIATOR,
            round_number=1,
            content="观点"
        )

        task.add_speech(speech)
        assert len(task.speeches) == 1
        assert task.speeches[0].content == "观点"

    def test_add_intervention_to_task(self):
        """测试添加干预记录到任务"""
        task = DebateTask(
            task_id="task001",
            title="Test",
            requirement="test",
            state="INIT",
            target_rounds=1,
            model_ids=["gpt-4"]
        )

        intervention = InterventionInfo(
            action=InterventionAction.MODIFY,
            content="用户意见"
        )

        task.add_intervention(intervention)
        assert len(task.interventions) == 1

    def test_task_to_dict(self):
        """测试任务转字典"""
        task = DebateTask(
            task_id="task001",
            title="Test",
            requirement="test",
            state="MODEL_GENERATING",
            target_rounds=2,
            model_ids=["gpt-4"],
            status=TaskStatus.RUNNING
        )

        d = task.to_dict()
        assert d['task_id'] == "task001"
        assert d['state'] == "MODEL_GENERATING"
        assert d['status'] == 'RUNNING'
        assert isinstance(d['created_at'], str)

    def test_task_from_dict(self):
        """测试从字典构造任务"""
        data = {
            'task_id': 'task002',
            'title': 'AI Ethics',
            'requirement': 'AI的伦理问题',
            'state': 'INIT',
            'target_rounds': 3,
            'model_ids': ['gpt-4', 'claude-3'],
            'current_round': 1,
            'current_model_index': 0,
            'status': 'RUNNING',
            'speeches': [],
            'interventions': [],
            'tool_calls': []
        }
        task = DebateTask.from_dict(data)
        assert task.task_id == 'task002'
        assert task.target_rounds == 3
        assert task.status == TaskStatus.RUNNING

    def test_task_with_nested_data(self):
        """测试包含嵌套数据的任务序列化"""
        task = DebateTask(
            task_id="task003",
            title="Test",
            requirement="test",
            state="INIT",
            target_rounds=1,
            model_ids=["gpt-4"]
        )

        # 添加发言
        task.add_speech(SpeechRecord(
            model_id="gpt-4",
            model_name="GPT-4",
            role=RoleType.INITIATOR,
            round_number=1,
            content="意见"
        ))

        # 转字典再转回来
        d = task.to_dict()
        task2 = DebateTask.from_dict(d)

        assert len(task2.speeches) == 1
        assert task2.speeches[0].role == RoleType.INITIATOR


class TestAgentTurn:
    """Agent 循环回合测试"""

    def test_create_agent_turn(self):
        """测试创建代理回合"""
        turn = AgentTurn(
            turn_number=1,
            agent_name="debate_agent",
            task_id="task001",
            prompt="请立论说明...",
            status="THINKING"
        )
        assert turn.turn_number == 1
        assert turn.status == "THINKING"

    def test_agent_turn_to_dict(self):
        """测试代理回合转字典"""
        turn = AgentTurn(
            turn_number=2,
            agent_name="debate_agent",
            task_id="task001",
            prompt="请反驳...",
            response="这个观点有问题...",
            status="COMPLETED",
            tokens_used=250
        )
        d = turn.to_dict()
        assert d['turn_number'] == 2
        assert d['response'] == "这个观点有问题..."
        assert d['tokens_used'] == 250

    def test_agent_turn_from_dict(self):
        """测试从字典构造代理回合"""
        data = {
            'turn_number': 3,
            'agent_name': 'debate_agent',
            'task_id': 'task001',
            'prompt': 'prompt text',
            'status': 'COMPLETED',
            'response': 'response text',
            'tokens_used': 200,
            'tool_calls_executed': []
        }
        turn = AgentTurn.from_dict(data)
        assert turn.turn_number == 3
        assert turn.status == "COMPLETED"


class TestModelIntegration:
    """模型整体集成测试"""

    def test_full_debate_lifecycle(self):
        """测试完整的辩论生命周期"""
        # 创建任务
        task = DebateTask(
            task_id="full_test",
            title="辩论题目",
            requirement="某个观点的讨论",
            state="INIT",
            target_rounds=2,
            model_ids=["model-a", "model-b"]
        )

        # 第一轮第一个模型（立论者）
        task.add_speech(SpeechRecord(
            model_id="model-a",
            model_name="Model A",
            role=RoleType.INITIATOR,
            round_number=1,
            content="我的立论是...",
            tokens_used=100
        ))

        # 第一轮第二个模型（进化者）
        task.add_speech(SpeechRecord(
            model_id="model-b",
            model_name="Model B",
            role=RoleType.EVOLVER,
            round_number=1,
            content="我的进化观点是...",
            tokens_used=120
        ))

        # 用户干预
        task.add_intervention(InterventionInfo(
            action=InterventionAction.MODIFY,
            content="请重点讨论..."
        ))

        # 验证
        assert len(task.speeches) == 2
        assert len(task.interventions) == 1
        assert task.speeches[0].role == RoleType.INITIATOR
        assert task.speeches[1].role == RoleType.EVOLVER

        # 序列化和反序列化
        d = task.to_dict()
        task2 = DebateTask.from_dict(d)

        assert len(task2.speeches) == 2
        assert task2.speeches[0].content == "我的立论是..."
        assert task2.interventions[0].content == "请重点讨论..."
