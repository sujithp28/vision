"""Video Planner API Endpoints.

This module provides endpoints for planning video content using AI assistance.
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

import logging

from packages.shared.errors import public_error_message
from visionforgeai.services.llm_service import get_llm_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/video/planner", tags=["video-planning"])


class VideoPlannerRequest(BaseModel):
    """Request model for video planning."""
    prompt: str = Field(..., description="The video topic or idea to plan")
    target_audience: Optional[str] = Field(
        None, description="Target audience for the video (e.g., 'children aged 5-8')"
    )
    video_length: Optional[int] = Field(
        None, description="Desired video length in minutes"
    )
    educational_goal: Optional[str] = Field(
        None, description="Specific educational goal or learning objective"
    )
    include_activities: bool = Field(
        default=False, description="Whether to include suggested activities"
    )
    include_assessment: bool = Field(
        default=False, description="Whether to include assessment ideas"
    )


class VideoPlannerResponse(BaseModel):
    """Response model for video planning."""
    video_plan: str = Field(..., description="The generated video plan")
    prompt_used: str = Field(..., description="The prompt that was used for generation")
    model_used: str = Field(..., description="The LLM model used for generation")
    tokens_used: Optional[int] = Field(
        None, description="Number of tokens consumed"
    )


# Prompt templates for different educational contexts
PROMPT_TEMPLATES = {
    "educational_kids": """
Create a detailed video plan for an educational video for children aged {age_group} about the topic: {topic}.

The video should be approximately {duration} minutes long and focus on {learning_objective}.

Please include:
1. Hook/Introduction (how to grab children's attention)
2. Main content segments with clear explanations
3. Visual suggestions (animations, demonstrations, etc.)
4. Engagement techniques (questions, calls-to-action)
5. Summary and call-to-action

{additional_sections}
""",
    "educational_general": """
Create a detailed video plan for an educational video about the topic: {topic}.

Target audience: {target_audience}
Video length: {video_length} minutes
Educational goal: {educational_goal}

Please include:
1. Engaging introduction
2. Main content broken into logical segments
3. Visual and audio suggestions
4. Interactive elements or demonstrations
5. Conclusion with key takeaways
6. {additional_sections}
""",
    "general": """
Create a comprehensive video plan for the topic: {topic}.

{additional_context}

Please provide:
1. Video concept and hook
2. Detailed outline with timestamps
3. Key points to cover
4. Visual and audio suggestions
5. Engagement strategies
6. Call-to-action
""",
}


def choose_template(request: VideoPlannerRequest) -> str:
    """Pick the template key that fits the request's audience and goal."""
    if request.target_audience and "children" in request.target_audience.lower():
        return "educational_kids"
    if request.target_audience or request.educational_goal:
        return "educational_general"
    return "general"


def _sections_text(request: VideoPlannerRequest) -> str:
    sections = []
    if request.include_activities:
        sections.append("Suggested hands-on activities or experiments")
    if request.include_assessment:
        sections.append("Assessment ideas to check understanding")
    if not sections:
        return "No additional sections requested"
    return "\n".join(f"- {section}" for section in sections)


def _general_context(request: VideoPlannerRequest) -> str:
    lines = []
    if request.target_audience:
        lines.append(f"Target audience: {request.target_audience}")
    if request.video_length:
        lines.append(f"Desired length: {request.video_length} minutes")
    if request.educational_goal:
        lines.append(f"Educational goal: {request.educational_goal}")
    if request.include_activities:
        lines.append("Include suggestions for hands-on activities")
    if request.include_assessment:
        lines.append("Include ideas for assessment or knowledge checks")
    return "\n".join(lines)


def render_template(template_key: str, request: VideoPlannerRequest) -> str:
    """Fill the named template with the request's fields."""
    template = PROMPT_TEMPLATES[template_key]
    if template_key == "educational_kids":
        return template.format(
            age_group=request.target_audience or "children",
            topic=request.prompt,
            duration=request.video_length or 5,
            learning_objective=request.educational_goal or "educational content",
            additional_sections=_sections_text(request),
        )
    if template_key == "educational_general":
        return template.format(
            topic=request.prompt,
            target_audience=request.target_audience or "general audience",
            video_length=request.video_length or 5,
            educational_goal=request.educational_goal or "educational content",
            additional_sections=_sections_text(request),
        )
    return template.format(topic=request.prompt, additional_context=_general_context(request))


def build_prompt(request: VideoPlannerRequest) -> str:
    """Build a prompt for video planning based on the request."""
    return render_template(choose_template(request), request)


@router.post("/", response_model=VideoPlannerResponse)
async def create_video_plan(request: VideoPlannerRequest):
    """Create a video plan using AI assistance.

    This endpoint takes a video topic/idea and generates a detailed plan
    including structure, content suggestions, and engagement strategies.
    """
    try:
        # Build the prompt using templates
        prompt = build_prompt(request)

        # Get LLM service
        llm_service = get_llm_service()

        # Generate the video plan
        video_plan = await llm_service.generate_text(
            prompt=prompt,
            max_tokens=1500,  # Allow for detailed plans
            temperature=0.7  # Balance creativity and coherence
        )

        # Get provider info for response
        provider_info = llm_service.get_provider_info()

        return VideoPlannerResponse(
            video_plan=video_plan.strip(),
            prompt_used=prompt,
            model_used=provider_info.get("model", "unknown"),
            tokens_used=None  # TODO: Extract from usage if available
        )

    except Exception as e:
        logger.exception("Video plan generation failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=public_error_message(e),
        ) from e


@router.get("/templates")
async def get_prompt_templates():
    """Get available prompt templates for video planning."""
    return {
        "templates": list(PROMPT_TEMPLATES.keys()),
        "description": "Pre-defined prompts for different educational contexts"
    }


@router.post("/templates/{template_name}")
async def use_template(template_name: str, request: VideoPlannerRequest):
    """Use a specific template for video planning."""
    if template_name not in PROMPT_TEMPLATES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Template '{template_name}' not found"
        )

    prompt = render_template(template_name, request)

    try:
        llm_service = get_llm_service()
        video_plan = await llm_service.generate_text(
            prompt=prompt,
            max_tokens=1500,
            temperature=0.7
        )

        provider_info = llm_service.get_provider_info()

        return VideoPlannerResponse(
            video_plan=video_plan.strip(),
            prompt_used=prompt,
            model_used=provider_info.get("model", "unknown"),
            tokens_used=None
        )

    except Exception as e:
        logger.exception("Video plan generation (template) failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=public_error_message(e),
        ) from e
