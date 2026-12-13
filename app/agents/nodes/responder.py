import time
import logfire
from app.agents.state import AgentState
from app.config import settings
from app import gateway


def generate_node(state: AgentState):
    """
    Synthesizes a response using both Documentation Context AND Conversation History.
    """
    query = state["current_query"]

    history_str = ""
    for msg in state["messages"][:-1]:
        role = "User" if msg["role"] == "user" else "Assistant"
        history_str += f"{role}: {msg['content']}\n"

    user_msg = state["messages"][-1]["content"] if state["messages"] else ""

    if query == "CONVERSATIONAL":
        logfire.info("Generating conversational response using memory.")
        prompt = f"""
        You are a friendly and helpful Enterprise AI Assistant.
        Answer the user's latest message using the CONVERSATION HISTORY below.

        CONVERSATION HISTORY:
        {history_str}

        LATEST MESSAGE:
        "{user_msg}"
        """
    else:
        # Check if threshold left zero documents
        docs = [d for d in state.get("documents", []) if d and str(d).strip()]
        if not docs:
            logfire.info("Zero documents passed retrieval threshold — returning grounded refusal.")
            refusal = "I do not have enough context in the documentation to answer this question accurately."
            return {
                "final_answer": refusal,
                "status": "Insufficient context.",
                "plan": state.get("plan", []) + ["Refusal: Insufficient Context"],
                "messages": [{"role": "assistant", "content": refusal}],
                "model_used": None
            }

        logfire.info("Generating technical RAG response.")
        max_context_chars = 25000
        full_context = ""

        for doc in docs:
            if len(full_context) + len(doc) < max_context_chars:
                full_context += doc + "\n\n"
            else:
                logfire.warning("Context truncated to fit Groq TPM limits.")
                break


        prompt = f"""
        You are a Senior Technical Architect.
        Answer the user question strictly using ONLY the facts directly stated in the TECHNICAL CONTEXT provided below.

        CRITICAL GROUNDING RULES:
        1. Answer ONLY from the provided TECHNICAL CONTEXT. Do not speculate, extrapolate, or use outside knowledge.
        2. If the TECHNICAL CONTEXT does not contain the specific facts needed to answer the question, respond:
           "I cannot answer this question as the required information is not found in the documentation."
        3. Do NOT invent flags, parameters, YAML fields, or command syntax not shown in the context.

        TECHNICAL CONTEXT:
        {full_context}

        CONVERSATION HISTORY:
        {history_str}

        USER QUESTION:
        "{user_msg}"
        """

    with logfire.span("✍️ LLM Synthesis"):
        max_tokens = 200 if query == "CONVERSATIONAL" else 400
        create_params = {
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "max_tokens": max_tokens,
        }

        try:
            response = gateway.execute_gateway_chat(**create_params)

            content = response.choices[0].message.content
            model_returned = getattr(response, "model", None) or settings.GROQ_MODEL
            return {
                "final_answer": content,
                "status": "Response generated.",
                "plan": state["plan"],
                "messages": [{"role": "assistant", "content": content}],
                "model_used": model_returned
            }

        except Exception as e:
            err_msg = str(e).lower()
            logfire.error("Generation failed", error_type=type(e).__name__)
            if "429" in err_msg or "rate limit" in err_msg:
                fallback_reply = "I apologize, but our reasoning service is currently experiencing very high demand (rate limit reached). Please wait a few moments and try again."
            else:
                fallback_reply = "I apologize, but the reasoning service is temporarily unavailable due to a technical error. Please try again shortly."

            return {
                "final_answer": fallback_reply,
                "status": "error",
                "plan": state["plan"] + ["Error: LLM Generation Failed"],
                "messages": [{"role": "assistant", "content": fallback_reply}],
                "model_used": None
            }

