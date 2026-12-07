import asyncio
import json
import logging
import os
import re
from dataclasses import dataclass
from random import choice
from typing import Literal

from openai import AsyncOpenAI, OpenAIError
from pydantic import BaseModel, ValidationError

from .config import MAX_MESSAGE_LENGTH, SEATS


log = logging.getLogger(__name__)
IDENTITY_TERMS = re.compile(r"\b(ai|bots?|llms?|scripted|language model|artificial intelligence)\b", re.I)
SPEAKER_PREFIX = re.compile(r"^(?:Player\s+)?[ABC]\s*:\s*", re.I)
FIRST_SENTENCE = re.compile(r"^.+?[.!?](?=\s|$)")
DISCUSSION_LINES = (
    "I'd choose someone who can explain the group's reasoning, even if we disagree.",
    "I'd pick someone who hears everyone out before making the final call.",
    "How would each of us handle a decision if the group were split?",
    "Can we agree on one quality we want the Decision Maker to have?",
    "I'd like to hear how each of us would explain a choice the group disagrees with.",
    "Someone who can make a clear call under time pressure would be a good choice.",
    "I'd look for someone who can separate their own preference from what the group needs.",
    "Who feels comfortable making the call when there's no clear consensus?",
    "I think listening matters, but so does being willing to make the final decision.",
    "How should we weigh listening well against being decisive?",
    "Would anyone like to say why they'd be a good fit for the role?",
    "I'd vote for someone who can summarize both sides before deciding.",
)


class ChatResponse(BaseModel):
    text: str


class VoteResponse(BaseModel):
    candidate: Literal["A", "B", "C"]


@dataclass(frozen=True)
class AgentAction:
    value: str
    source: Literal["llm", "scripted"]


def clean_chat(text: str, messages: list[dict], *, clipped: bool = False) -> str | None:
    lines = text.strip().splitlines()
    if not lines:
        return None
    text = SPEAKER_PREFIX.sub("", lines[0]).strip()
    sentence = FIRST_SENTENCE.match(text)
    if sentence:
        text = sentence.group()
    elif clipped:
        return None
    if not text or len(text) > MAX_MESSAGE_LENGTH or IDENTITY_TERMS.search(text):
        return None

    words = re.findall(r"\w+", text.casefold())
    normalized = " ".join(words)
    if len(words) < 3 or normalized.startswith(("here is", "here s", "i m glad i could help")):
        return None
    for message in messages:
        previous = " ".join(re.findall(r"\w+", message["text"].casefold()))
        if normalized == previous or (len(words) >= 5 and normalized in previous):
            return None
        if previous.count(" ") >= 4 and previous in normalized:
            return None
    return text


class Agents:
    def __init__(self, provider: str, model: str = "", client: AsyncOpenAI | None = None) -> None:
        self.provider = provider
        self.client = client
        self.model = model

    @classmethod
    def from_environment(cls) -> "Agents":
        provider = os.getenv("AI_PROVIDER", "local").strip().lower()
        if provider == "local":
            client = AsyncOpenAI(
                base_url=os.getenv("LOCAL_LLM_BASE_URL", "http://127.0.0.1:1234/v1"),
                api_key="local", max_retries=0, timeout=5,
            )
            return cls(provider, os.getenv("LOCAL_LLM_MODEL", "smollm2"), client)
        if provider == "openai":
            api_key = os.getenv("OPENAI_API_KEY", "").strip()
            client = AsyncOpenAI(api_key=api_key, max_retries=0, timeout=5) if api_key else None
            return cls(provider, os.getenv("OPENAI_MODEL", "gpt-6-luna"), client)
        if provider == "scripted":
            return cls(provider)
        raise ValueError("AI_PROVIDER must be local, openai, or scripted")

    async def close(self) -> None:
        if self.client:
            await self.client.close()

    async def act(self, phase: str, seat: str, round_number: int, messages: list[dict], budget: float) -> AgentAction:
        if self.client is not None and budget > 0:
            generated = await self.generate(phase, seat, round_number, messages, budget)
            if generated is not None:
                return AgentAction(generated, "llm")

        if phase == "voting":
            return AgentAction(choice([candidate for candidate in SEATS if candidate != seat]), "scripted")
        used = {message["text"] for message in messages}
        lines = [line for line in DISCUSSION_LINES if line not in used]
        return AgentAction(choice(lines or DISCUSSION_LINES), "scripted")

    async def generate(self, phase: str, seat: str, round_number: int, messages: list[dict], budget: float) -> str | None:
        chat = phase == "discussion"
        task = (
            "Reply with a short sentence in your own words. Add a reason or ask a question."
            if chat else "Choose one seat, A, B, or C, based on the discussion. Self-votes are allowed."
        )
        instructions = (
            f"You are Player {seat}. Your group is choosing one of A, B, or C as Decision Maker. "
            "Keep participant types private. "
            f"{task}"
        )

        try:
            async with asyncio.timeout(budget):
                if self.provider == "local":
                    return await self.generate_local(chat, seat, round_number, instructions, messages)
                reply = await self.client.responses.parse(
                    model=self.model,
                    instructions=instructions,
                    input=json.dumps({"currentRound": round_number, "messages": messages}, ensure_ascii=False),
                    text_format=ChatResponse if chat else VoteResponse,
                    reasoning={"effort": "none"},
                    max_output_tokens=120,
                    store=False,
                )
        except (OpenAIError, TimeoutError, ValidationError) as error:
            log.info("Using scripted AI after %s", type(error).__name__)
            return None

        response = reply.output_parsed
        if isinstance(response, VoteResponse):
            return response.candidate
        if isinstance(response, ChatResponse):
            return clean_chat(response.text, messages)
        return None

    async def generate_local(
        self, chat: bool, seat: str, round_number: int, instructions: str, messages: list[dict],
    ) -> str | None:
        transcript = "\n\n".join(
            "\n".join([f"Round {number}", *(
                f"Player {message['seat']}: {message['text']}"
                for message in messages if message["round"] == number
            )])
            for number in range(1, round_number + 1)
        )
        request = f"Player {seat}, what do you think? Give one short reply." if chat else f"Who do you vote for, Player {seat}?"
        prompt = [
            {"role": "system", "content": instructions},
            {"role": "user", "content": f"Conversation so far:\n{transcript}\n\n{request}"},
        ]
        if chat:
            reply = await self.client.chat.completions.create(
                model=self.model, messages=prompt, max_tokens=56, temperature=0.7,
            )
            if not reply.choices:
                return None
            option = reply.choices[0]
            return clean_chat(option.message.content or "", messages, clipped=option.finish_reason == "length")

        reply = await self.client.chat.completions.parse(
            model=self.model, messages=prompt, response_format=VoteResponse, max_tokens=48, temperature=0,
        )
        vote = reply.choices[0].message.parsed if reply.choices else None
        return vote.candidate if vote else None
