package ap.approval_test

import rego.v1

import data.ap.approval

test_auto_small_clean if {
	approval.required_role == "auto" with input as {"amount": 50000, "clean": true, "fraud_flags": []}
}

test_fraud_overrides if {
	approval.required_role == "fraud_review" with input as {"amount": 100, "clean": true, "fraud_flags": ["bank change"]}
}

test_sod_blocks_self_approval if {
	not approval.allow_approval with input as {"amount": 500000, "clean": false, "fraud_flags": [],
		"submitted_by": "mgr1", "approver": {"user": "mgr1", "roles": ["ap_manager"]}}
}

test_cfo_can_cover_manager if {
	approval.allow_approval with input as {"amount": 500000, "clean": false, "fraud_flags": [],
		"submitted_by": "clerk1", "approver": {"user": "cfo1", "roles": ["cfo"]}}
}
