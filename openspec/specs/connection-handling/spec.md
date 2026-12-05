# connection-handling Specification

## Purpose

Describes sigsvc's internal connection processing model: in-process state, sequential per-connection handling and concurrent disconnect handling. Shared contracts and system context live in the `yag-specs` store.

## Requirements

### Requirement: Disconnect handling runs concurrently
sigsvc SHALL handle a closed connection in a separate task, possibly while that connection's message handler is still awaiting. If the peer is still in the registry, it SHALL remove the peer, list the peer's sessions from yagsvc, and end each one (soft for consumers, hard for producers). A peer already removed by the other side's `endSession` SHALL be ignored. An error in this task SHALL abort the remaining sessions.
Owner: sigsvc · [Confirmed] · Evidence: sigsvc `biz/webrtc.py:49-75,226-234`. Issue: X-36.

#### Scenario: Unregistered peer disconnects
- **WHEN** a peer that never sent `setPeerStatus` disconnects
- **THEN** the close task raises an unknown-peer error, which is only logged

### Requirement: Single-process state and sequential per-connection processing
sigsvc SHALL keep its peer registry, the consumer→producer map and its session cache in process memory, with no locks. It SHALL handle one connection's messages strictly in order, so a `createSession` can block that connection for up to 55 s. Different connections SHALL interleave on one event loop.
Owner: sigsvc · [Confirmed] · Evidence: sigsvc `biz/webrtc.py:42-46,235-274`, `biz/sessions_manager.py:24`.

#### Scenario: Long createSession
- **WHEN** yagsvc takes 40 s to place a container
- **THEN** that consumer's next messages wait until `sessionCreated` or `error`
