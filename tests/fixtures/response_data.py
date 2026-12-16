_segment_override_feature_state = {
    "multivariate_feature_state_values": [],
    "feature_state_value": "segment_override",
    "featurestate_uuid": "a1b2c3d4-5e6f-7g8h-9i0j-k1l2m3n4o5p6",
    "feature": {
        "name": "feature_2",
        "type": "STANDARD",
        "id": 2,
    },
    "enabled": True,
}


_environment_feature_state_1 = {
    "multivariate_feature_state_values": [],
    "feature_state_value": "feature_1_value",
    "featurestate_uuid": "8c0a77ba-d07c-4e48-9adb-de5e21c29f7d",
    "feature": {
        "name": "feature_1",
        "type": "STANDARD",
        "id": 1,
    },
    "enabled": False,
}


_environment_feature_state_2 = {
    "multivariate_feature_state_values": [],
    "feature_state_value": "2.3",
    "featurestate_uuid": "f2d7a3b9-8c41-4e57-9fdb-ae6e32d39g8e",
    "feature": {
        "name": "feature_2",
        "type": "STANDARD",
        "id": 2,
    },
    "enabled": True,
}


_environment_feature_state_3 = {
    "multivariate_feature_state_values": [],
    "feature_state_value": None,
    "featurestate_uuid": "d3f8b4c2-7a41-5f68-0gec-bf7f43e40h9f",
    "feature": {
        "name": "feature_3",
        "type": "STANDARD",
        "id": 3,
    },
    "enabled": False,
}


_multivariate_feature_state = {
    "multivariate_feature_state_values": [
        {
            "id": 1,
            "multivariate_feature_option": {"id": 1, "value": "variant_a"},
            "percentage_allocation": 50,
        },
        {
            "id": 2,
            "multivariate_feature_option": {"id": 2, "value": "variant_b"},
            "percentage_allocation": 50,
        },
    ],
    "feature_state_value": "control",
    "featurestate_uuid": "e4g9c5d3-8b52-6g79-1hfd-cg8g54f51i0g",
    "feature": {
        "name": "mv_feature",
        "type": "MULTIVARIATE",
        "id": 4,
    },
    "enabled": True,
}


_segment_1 = {
    "name": "segment_1",
    "rules": [
        {
            "conditions": [],
            "type": "ALL",
            "rules": [
                {
                    "conditions": [
                        {
                            "value": "test",
                            "operator": "EQUAL",
                            "property_": "first_name",
                        }
                    ],
                    "type": "ANY",
                    "rules": [],
                }
            ],
        }
    ],
    "id": 1,
    "feature_states": [_segment_override_feature_state],
}


_project_1 = {
    "name": "project-1",
    "organisation": {
        "feature_analytics": False,
        "name": "org-1",
        "id": 1,
        "persist_trait_data": True,
        "stop_serving_flags": False,
    },
    "id": 1,
    "hide_disabled_flags": False,
    "segments": [_segment_1],
    "server_key_only_feature_ids": [3],
}

environment_1_api_key = "environment_1_api_key"


environment_1 = {
    "updated_at": "1969-07-20T20:17:40Z",
    "name": "environment_1",
    "feature_states": [
        _environment_feature_state_1,
        _environment_feature_state_2,
        _environment_feature_state_3,
    ],
    "identity_overrides": [
        {
            "identifier": "overridden-id",
            "identity_uuid": "0f21cde8-63c5-4e50-baca-87897fa6cd01",
            "created_date": "2019-08-27T14:53:45.698555Z",
            "updated_at": "2023-07-14 16:12:00.000000",
            "environment_api_key": environment_1_api_key,
            "identity_features": [
                {
                    "id": 1,
                    "feature": {"id": 1, "name": "feature_1", "type": "STANDARD"},
                    "featurestate_uuid": "1bddb9a5-7e59-42c6-9be9-625fa369749f",
                    "feature_state_value": "identity_override",
                    "enabled": True,
                    "environment": 1,
                }
            ],
        }
    ],
    "api_key": environment_1_api_key,
    "project": _project_1,
    "id": 1,
}


# Project with hide_disabled_flags enabled
_project_with_hide_disabled_flags = {
    "name": "project-with-hide-disabled-flags",
    "organisation": {
        "feature_analytics": False,
        "name": "org-1",
        "id": 1,
        "persist_trait_data": True,
        "stop_serving_flags": False,
    },
    "id": 2,
    "hide_disabled_flags": True,
    "segments": [_segment_1],
    "server_key_only_feature_ids": [],
}


environment_with_hide_disabled_flags = {
    "updated_at": "1969-07-20T20:17:40Z",
    "name": "environment_with_hide_disabled_flags",
    "feature_states": [
        _environment_feature_state_1,
        _environment_feature_state_2,
        _environment_feature_state_3,
    ],
    "identity_overrides": [],
    "api_key": "env_with_hide_disabled_key",
    "project": _project_with_hide_disabled_flags,
    "id": 2,
}


_project_with_multivariate = {
    "name": "project-with-multivariate",
    "organisation": {
        "feature_analytics": False,
        "name": "org-1",
        "id": 1,
        "persist_trait_data": True,
        "stop_serving_flags": False,
    },
    "id": 3,
    "hide_disabled_flags": False,
    "segments": [],
    "server_key_only_feature_ids": [],
}


environment_with_multivariate_feature = {
    "updated_at": "1969-07-20T20:17:40Z",
    "name": "environment_with_multivariate",
    "feature_states": [
        _environment_feature_state_1,
        _multivariate_feature_state,
    ],
    "identity_overrides": [],
    "api_key": "env_with_multivariate_key",
    "project": _project_with_multivariate,
    "id": 3,
}


_experiment = {"id": 1, "name": "checkout_experiment"}

_experiment_feature = {"name": "checkout_cta", "type": "MULTIVARIATE", "id": 5}

_experiment_environment_feature_state = {
    "multivariate_feature_state_values": [],
    "feature_state_value": "control_value",
    "featurestate_uuid": "5b0f8e0e-4c3b-4a52-9a43-2f3c1a6f0d11",
    "feature": _experiment_feature,
    "enabled": True,
    "metadata": {"experiment": {**_experiment, "in_experiment": False}},
}

_experiment_rollout_feature_state = {
    "multivariate_feature_state_values": [
        {
            "id": 3,
            "multivariate_feature_option": {
                "id": 3,
                "value": "variant_value",
                "key": "variant-a",
            },
            "percentage_allocation": 100,
        },
    ],
    "feature_state_value": "control_value",
    "featurestate_uuid": "9d6e2a71-1f0b-4a1e-8f4e-6c2b7d9a3e22",
    "feature": _experiment_feature,
    "enabled": True,
    "feature_segment": {"priority": 0},
    "metadata": {"experiment": {**_experiment, "in_experiment": True}},
}

_experiment_rollout_segment = {
    "name": "experiment-1-rollout",
    "rules": [
        {
            "conditions": [],
            "type": "ALL",
            "rules": [
                {
                    "conditions": [
                        {
                            "value": "beta",
                            "operator": "EQUAL",
                            "property_": "plan",
                        }
                    ],
                    "type": "ANY",
                    "rules": [],
                }
            ],
        }
    ],
    "id": 2,
    "feature_states": [_experiment_rollout_feature_state],
}

_project_with_experiment = {
    "name": "project-with-experiment",
    "organisation": {
        "feature_analytics": False,
        "name": "org-1",
        "id": 1,
        "persist_trait_data": True,
        "stop_serving_flags": False,
    },
    "id": 4,
    "hide_disabled_flags": False,
    "segments": [_experiment_rollout_segment],
    "server_key_only_feature_ids": [],
}


environment_with_experiment = {
    "updated_at": "1969-07-20T20:17:40Z",
    "name": "environment_with_experiment",
    "feature_states": [_experiment_environment_feature_state],
    "identity_overrides": [],
    "api_key": "env_with_experiment_key",
    "project": _project_with_experiment,
    "id": 4,
}
