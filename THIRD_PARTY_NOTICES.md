# Third-party notices

RoadPulse is an independent coursework project built on the open-source Ultralytics
repository. It is not an official Ultralytics product and is not endorsed by Ultralytics.

## Ultralytics YOLO

- Upstream: <https://github.com/ultralytics/ultralytics>
- Baseline release: `v8.4.250`
- Baseline commit: `fb789f2e537f592f3b768619e4a21cb1aebdffbf`
- License: GNU Affero General Public License v3.0 (the repository-root `LICENSE` is
  retained from upstream).
- Upstream README snapshot: [`UPSTREAM_README.md`](UPSTREAM_README.md).

RoadPulse's own application layer lives in `roadpulse/`, `app.py`, and supporting
documentation/tests. Those additions are distributed under the same AGPL-3.0 terms.
The upstream framework supplies model architectures, pretrained inference, tracking,
training/validation, export, and documentation. The RoadPulse contribution is the
traffic-counting application layer; it does not claim authorship of Ultralytics.

## Pretrained weights

The application uses `yolo26n.pt`, downloaded from Ultralytics' official asset release on
first run. Model weights are not committed to this repository. The exact weight file
SHA-256, size, runtime versions, and run parameters are recorded in each demo report.
Use of Ultralytics software and models is subject to its AGPL-3.0 licensing and
Ultralytics' terms; commercial users should review the upstream licensing page:
<https://www.ultralytics.com/license>.

## Sample videos

The sample videos in `sample_data/` are CC BY 4.0 works from Intel IoT DevKit Sample
Videos. Attribution, commit, checksums and license details are in
[`sample_data/PROVENANCE.md`](sample_data/PROVENANCE.md).

