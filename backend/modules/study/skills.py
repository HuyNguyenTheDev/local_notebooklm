"""Every skill. To add one, write a workflow and list it here: the endpoints and the job stay."""

from backend.ai.workflows.mindmap import Mindmap, create_mindmap, show_mindmap
from backend.ai.workflows.quiz import Quiz, QuizInput, create_quiz, show_quiz
from backend.ai.workflows.skill import Skill, StudyInput

SKILLS = {
    "mindmap": Skill(StudyInput, Mindmap, create_mindmap, show_mindmap),
    "quiz": Skill(QuizInput, Quiz, create_quiz, show_quiz),
}
