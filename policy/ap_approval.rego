# Approval policy for AP. input = {"amount", "clean", "fraud_flags": [..], "submitted_by", "approver": {"user", "roles"}}
# Two queries are used: required_role (routing) and allow_approval (when a human clicks Approve).
package ap.approval

import rego.v1

required_role := "fraud_review" if count(input.fraud_flags) > 0

required_role := "auto" if {
	count(input.fraud_flags) == 0
	input.clean
	input.amount <= 100000
}

required_role := "ap_manager" if {
	count(input.fraud_flags) == 0
	not auto_ok
	input.amount <= 1000000
}

required_role := "cfo" if {
	count(input.fraud_flags) == 0
	input.amount > 1000000
}

auto_ok if {
	input.clean
	input.amount <= 100000
}

default allow_approval := false

# Segregation of duties: the submitter can never approve their own invoice
allow_approval if {
	input.approver.user != input.submitted_by
	required_role in input.approver.roles
}

# A CFO can approve anything an AP manager can
allow_approval if {
	input.approver.user != input.submitted_by
	required_role == "ap_manager"
	"cfo" in input.approver.roles
}
