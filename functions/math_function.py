async def handle(body):
    operation = body.get('operation', 'add')
    a = body.get('a', 0)
    b = body.get('b', 0)

    result = None
    if operation == 'add':
        result = a + b
    elif operation == 'subtract':
        result = a - b
    elif operation == 'multiply':
        result = a * b
    elif operation == 'divide':
        if b == 0:
            return {"error": "Division by zero"}
        result = a / b
    else:
        return {"error": f"Unknown operation: {operation}"}

    return {
        "operation": operation,
        "a": a,
        "b": b,
        "result": result
    }
