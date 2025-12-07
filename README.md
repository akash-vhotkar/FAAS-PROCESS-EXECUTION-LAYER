# FaaS Platform Architecture Guide

![Architecture Diagram](image.png)

## System Overview

**Goal**: Lightweight Function-as-a-Service platform that executes user-defined Python functions in isolated worker processes with automatic scaling and cleanup.

---

## Core Components

### 1. API Gateway (`gateway/`)

**Goal**: HTTP interface for users to register and invoke functions.

**Key Features**:

- REST API endpoints for function lifecycle management
- Automatic metrics collection via Prometheus middleware
- Request/response handling and error management

**Endpoints**:

- `POST /functions` - Register new function
- `POST /invoke/{function_id}` - Execute function
- `GET /functions/{function_id}` - Get function details
- `GET /metrics` - Prometheus metrics

---

### 2. Orchestrator (`orchestrator/`)

**Goal**: Manage worker lifecycle, route requests, and handle auto-scaling.

**Responsibilities**:

- Spawn and terminate worker processes
- Route invocations to available workers
- Track worker status (ready, busy, failed)
- Generate unique function IDs with timestamps
- Automatic idle worker cleanup

---

### 3. Runtime Host (`runtime_host.py`)

**Goal**: Execute user functions in isolated environments with resource limits.

**Features**:

- Dynamic function loading via importlib
- Resource limits (CPU, memory)
- Timeout enforcement
- HTTP server per worker

---

### 4. Cleanup Manager (`orchestrator/cleanup_manager.py`)

**Goal**: Automatically terminate idle workers to free resources.
**Configuration**:

- Check interval: **60 seconds**
- Idle timeout: **60 seconds**
- Respects `min_workers` setting

---

### 5. Monitoring (`monitoring/prometheus/`)

**Goal**: Track system performance and expose metrics.
**Metrics Collected**:

- HTTP request duration & count
- Request/response sizes
- Cold/warm starts
- Worker statistics
- Python process metrics (CPU, memory, GC)

## Process Isolation in Workers

**Why Isolation?**
Each worker runs as a **separate subprocess** to ensure:

- Memory safety (one function crash doesn't affect others)
- Resource limits per function
- Clean termination without affecting the platform

## Execution Layer Trade-offs: Containers vs Processes

**Container Based (Docker)**

1. High resources overhead we need to setup the container runtime and orchtestrator.
2. cold start higher latency because image pulling -> container creating -> running the container
3. No Control over the harewhere where the orchtestrator will run in container.
4. Limited execution time ( like 15 min for aws lambda)

**Process Based (Current)**

1. Overhead of cleaning the child process and resource allocation.
2. Less scalable ( high overohead of child process managment )
3. Need to manage the infra and take care of resources used in child process
4. Resource wastage if additional resources allocated.

### Recommendation for ARYA.ai

**Chose the process based execution when**

1. Moderate level of isolation because the os is still shared.
2. Cold start is with minimym latency because subprocess spawn in the same system.
3. performance is priority (where the cold start is also not accepted)
4. No sercuriry or isolation concern
5. Where we need control over the hardware where the child process is exeucting the handler.
6. Simple operations ( No container image building, composing and deployments)
7. Costing is concern ( low in cost because no additional repo registry and autoscalling groups are required )
8. Exampple: (small tasks )
   file reading, crypto operations

**Choose the container based execution when**

1. Strong isolation or compliance is required
2. Does not any load on the parent system ( easy to scale and deploye )
3. Cold start latency is acceptable.
4. No control over the hardware where the container is running.
5. Highly scalable and support to event driven systems.
6. No need to manage the infra
7. portable and easy to share with team members
8. Examples: ( Heavy Tasks )
   video, audio etc processing, data processing and compute heavy operations.

**Hybrid Approach**
consider process-based execution for latency-critical and small tasks and containers for long-running training jobs with strict isolation requirements.
