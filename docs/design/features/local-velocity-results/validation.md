# Local velocity result inspection validation

The feature reads user-selected local files in the browser. These checks cover
the result viewer and its trust labels; they do not replay the Python operator
or establish field accuracy, server jobs, host admission or release readiness.

## Adversarial requirement matrix

| requirement | adversarial check | gate |
|---|---|---|
| LVR-01 | Plant invalid sizes, duplicate decoded keys, invalid UTF-8, a wrong result hash and an unknown schema field; each must fail before admission. | `frontend/src/test/velocity-local.test.ts::adversarial: invalid envelopes, bytes, hashes and closed schemas fail admission` |
| LVR-02 | Delay the selected file read, change the manifest selection, then finish the old read; the stale result must not replace the last admitted one. | `frontend/e2e/local-velocity-results.spec.ts::adversarial: changing local selection discards delayed byte completion without replacing the view` |
| LVR-03 | Duplicate an original ray ID and alter a residual without changing its observation; reject both instead of attaching values to the wrong row. | `frontend/src/test/velocity-local.test.ts::adversarial: duplicate ray identity and inconsistent observed residual are refused` |
| LVR-04 | Select the learned model when the admitted result contains only classical arrays; refuse selection rather than returning the classical model under the learned label. | `frontend/src/test/velocity-local.test.ts::adversarial: an absent learned array is never replaced by the classical model` |
| LVR-05 | Set any field/held-out/online claim true and exceed the v2 KKT tolerance; reject the payload while preserving separate v1 and v2 schemas. | `frontend/src/test/velocity-local.test.ts::adversarial: producer claims cannot upgrade scalar binding to field or online acceptance` |
| LVR-06 | Exercise every scientific view at the smallest phone viewport with EN/ES and light/dark settings; horizontal overflow or broken linked keyboard controls must fail the gate. | `frontend/e2e/local-velocity-results.spec.ts::adversarial: six local views stay usable in EN/ES light/dark across four viewports` |

These gates prove result-reader and rendered-client behavior only. They do not
replay the Python ray operator or establish field accuracy, server-job
admission, host capacity or deployment readiness.
