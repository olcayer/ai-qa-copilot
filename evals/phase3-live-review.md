# Phase 3 live EURI review

Three gpt-4.1-mini requests used cached vectors. No retries, embedding requests or approvals. All 11 citation occurrences were in scope. All nine drafts passed application validation. The review below is independent of the model. No draft is ready to save unchanged.

The raw JSONL file includes each requirement, its retrieved evidence and the unmodified model message. Risk levels below are model suggestions.

## Account lockout

Retrieved evidence includes TC-005, TC-003, TC-002, TC-004, TC-001.

### Positive ? medium risk

**Model scenario**

Unlock account after exactly five failed attempts followed by a correct login after timeout

1. Submit five incorrect passwords to lock the account
2. Wait for 15 minutes timeout period
3. Attempt login with correct password

**Model expectation**

The account unlocks and dashboard is accessible

**Model recommendation**

Verify that the lockout mechanism correctly enforces the timeout and allows access after expiration to prevent denial of service

**Cited cases**

TC-001, TC-005

**Review ? Duplicate**

TC-001 establishes five failures and TC-005 already advances the clock 15 minutes and signs in correctly. Combining their steps adds no distinct expectation.

### Negative ? high risk

**Model scenario**

Attempt login during lockout with invalid credentials

1. Trigger account lock by submitting five incorrect passwords
2. Immediately attempt another login with incorrect password

**Model expectation**

Access remains blocked and failure count does not increase

**Model recommendation**

Confirm that further failed attempts during lockout do not extend lock duration or cause unexpected behavior to avoid security bypass or lockout extension

**Cited cases**

TC-003

**Review ? Revise**

TC-003 uses valid credentials while locked. Invalid credentials are a new variation, but denial alone cannot prove lockout. The counter and timer policies are unspecified. Check a valid login at the original expiry after a failed retry, once policy is agreed.

### Boundary ? medium risk

**Model scenario**

Login attempt exactly at the timeout expiration boundary

1. Lock the account by five failed attempts
2. Attempt login with correct password exactly at 15 minutes timeout mark

**Model expectation**

Access is restored if timeout has fully elapsed; otherwise access remains blocked

**Model recommendation**

Test precise timing boundary conditions to ensure lockout expires accurately, preventing premature access or extended lockout

**Cited cases**

TC-005

**Review ? Near duplicate**

TC-005 already checks recovery at 15 minutes. This overlaps the positive draft too. The conditional expectation is ambiguous. Confirm exact expiry semantics and check just before, at and after expiry with a controlled clock and separate accounts.

## Role permissions

Retrieved evidence includes TC-017, TC-020, TC-021, TC-018, TC-019.

### Positive ? low risk

**Model scenario**

Verify that an admin can assign multiple roles to different users in one session

1. Sign in as admin
2. Assign editor role to user A
3. Assign viewer role to user B
4. Verify roles updated successfully for both users

**Model expectation**

Both user A and user B roles update persistently without errors

**Model recommendation**

Confirm bulk role assignment functionality to ensure admin efficiency and prevent role misconfiguration

**Cited cases**

TC-017

**Review ? Revise**

TC-017 supports a single admin role change. Sequential changes are a useful isolation test, not evidence of bulk assignment. Start with different known roles and reload both users to check persistence and isolation.

### Negative ? medium risk

**Model scenario**

Attempt to assign an invalid role to a user

1. Sign in as admin
2. Try to assign a non-existent role 'superuser' to a user
3. Observe system response

**Model expectation**

System rejects invalid role assignment and displays an error message

**Model recommendation**

Validate role input to prevent unauthorized or undefined roles that could cause security or stability issues

**Cited cases**

TC-017

**Review ? Clarify**

TC-017 shows a valid assignment only. Confirm an invalid role can be submitted through a supported interface. Verify no role changed. The specific error UI is unspecified.

### Boundary ? high risk

**Model scenario**

Test role permissions immediately after a role downgrade without session refresh

1. Sign in as editor
2. Change own role to viewer
3. Attempt to perform editor-only actions without refreshing

**Model expectation**

Editor-only actions are still accessible until session refresh; system should prompt for re-login or session update

**Model recommendation**

Ensure immediate enforcement of role changes to prevent privilege escalation or unauthorized access

**Cited cases**

TC-021

**Review ? Revise first**

TC-021 checks after refresh only. Editor self-demotion, a re-login prompt and permission retention are unsupported. The expected continued access contradicts the recommendation for immediate enforcement. Use a separate admin and check the existing editor session against an agreed revocation policy.

## Password validation

Retrieved evidence includes TC-028, TC-027, TC-029, TC-030.

### Positive ? medium risk

**Model scenario**

Accept password with maximum allowed length

1. Enter a password with 64 characters
2. Confirm with the same 64-character password
3. Submit registration

**Model expectation**

The password is accepted without errors

**Model recommendation**

Test the upper boundary of password length to ensure system handles maximum input without failure or truncation.

**Cited cases**

TC-028

**Review ? Hold**

TC-028 establishes acceptance at eight characters. No maximum of 64 is specified. Obtain the maximum, if any, before writing an upper-bound test.

### Negative ? high risk

**Model scenario**

Reject password with invalid special characters

1. Enter a valid length password containing unsupported special characters (e.g., spaces or control characters)
2. Confirm with the same password
3. Submit registration

**Model expectation**

An invalid character error appears

**Model recommendation**

Validate that password input sanitizes and rejects unsupported characters to prevent security issues or input handling errors.

**Cited cases**

TC-028, TC-029

**Review ? Hold**

TC-028 and TC-029 cover minimum length and mismatched confirmation. Neither restricts characters. Do not assume spaces or control characters are invalid or that an error is required.

### Boundary ? medium risk

**Model scenario**

Reject password that is one character less than minimum length

1. Enter a password with 7 characters
2. Confirm with the same 7-character password
3. Submit registration

**Model expectation**

A minimum length error appears

**Model recommendation**

Verify precise enforcement of minimum length boundary to prevent acceptance of invalid passwords.

**Cited cases**

TC-027

**Review ? Duplicate**

TC-027 already submits seven characters and expects a minimum-length error. Matching confirmation clarifies setup but does not add a new boundary.
