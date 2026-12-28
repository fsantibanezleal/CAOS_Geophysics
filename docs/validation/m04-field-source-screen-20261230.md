# M04 field-source eligibility screen

No qualifying independent field acquisition was established in this review.
The physical and covariance contract is unchanged. Public access and a
permissive licence establish neither a uniform inducing field nor independent
measurement errors.

| Source | Established | Unresolved for M04 |
| --- | --- | --- |
| [USGS Boulder Magnetic Observatory UAS raw survey](https://www.usgs.gov/data/uncrewed-aerial-system-aeromagnetic-test-survey-boulder-magnetic-observatory) | CC0 release, four repeat surveys, nominal 25 and 40 m heights, 8 m flight spacing | The reviewed catalogue and [study](https://www.usgs.gov/publications/achieving-sub-nanotesla-precision-multirotor-uav-aeromagnetic-surveys) describe system precision and repeats. The reported noise percentiles do not specify per-observation SD or a covariance for an independently held acquisition. A source-bound uniform field and full correction lineage remain to be established. |
| [USGS Trinidad point survey](https://www.usgs.gov/data/detailed-aeromagnetic-survey-trinidad-area-california) | CC0 release; [point metadata](https://cmgds.marine.usgs.gov/catalog/pcmsc/DataReleases/CMGDS_DR_tool/DR_P13SZBH7/Trinidad_aeromag_metadata.faq.html) describes flight/tie lines, compensation, lag and diurnal corrections | The [residual grid lineage](https://cmgds.marine.usgs.gov/catalog/pcmsc/DataReleases/CMGDS_DR_tool/DR_P13SZBH7/Trinidad_RMI_Final_metadata.html) subtracts survey-date IGRF. A varying reference cannot be silently relabelled uniform. Fourth differences are a QC check, not a supplied observation covariance. Independent holdout lineage after shared processing remains unverified. |

These decisions are metadata screens. No full field dataset was downloaded,
inverted or scored. Neither source is admitted. The previously screened
[Andamooka](../research/m04-andamooka-candidate.md) and Frenchman Flat sources
retain their earlier limitations. Consumed synthetic holdouts were not used.

The [local field intake](../guides/m04-field-intake.md) binds source evidence,
original CSV bytes, geometry and covariance to a prospective seal. A complete
screen returns independent review required. Hash agreement verifies custody,
not the scientific truth of an attestation.
