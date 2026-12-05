"""`check`: is the job server reachable with this token, and does the model answer?"""

from techlatam_agent.flows import EXIT_OK, Context
from techlatam_agent.model import Message

PING_SYSTEM = "Answer with the single word OK."
PING_MAX_TOKENS = 16


async def run(ctx: Context) -> int:
    tools = await ctx.server.tools()
    await ctx.server.profile()  # an authenticated read: fails here when the token is refused
    names = ", ".join(t.name for t in tools)
    ctx.say(f"Job server: OK ({ctx.cfg.server_url}). {len(tools)} tools: {names}")
    model = ctx.build_model()
    ping = [Message("user", "ping")]
    ctx.budget.check(len(PING_SYSTEM) + 4, PING_MAX_TOKENS)
    reply = await model.complete(PING_SYSTEM, ping, [], PING_MAX_TOKENS)
    ctx.budget.add(reply.usage)
    ctx.say(f"Model: OK ({model.provider}/{model.name})")
    ctx.say(ctx.budget.summary())
    return EXIT_OK
