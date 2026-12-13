# Context: Product decisions

What we are building, for whom, and where the boundary sits. Read this before any other context file.

---

## Decisions

### D-00-1 — The product

A web application where a signed-in user uploads a road or dashcam video and receives it back annotated, with each detected object tracked across frames and classified as **Car, Van, Truck, Pedestrian or Cyclist**.

### D-00-2 — The pipeline, and why it is bigger than "wrap the model in an API"

The existing model classifies a tracklet it is *handed*. It cannot find objects. The application supplies the missing stages:

```
upload → validate → decode frames
       → detect per frame        (torchvision Faster R-CNN, COCO)
       → map COCO → 5 classes
       → track across frames     (forms tracklets)
       → per-track 32-frame window of 112×112 crops
       → 17-channel 2D pseudo-geometry
       → r3d_18 + Temporal FPN + BiLSTM
       → one label per track
       → annotated video + JSON
```

Only the fourth-from-last box is the existing model. Everything else is new.

### D-00-3 — Geometry replacement

The model's geometry branch consumes 17 channels derived from the **LiDAR** box pose, which an MP4 cannot provide. We replace them with 17 channels derived from **2D boxes**, keeping the channel count identical so `config.NUM_GEOMETRY_FEATURES` and every fusion dimension stay untouched. Specification in `03-model-serving.md`.

This requires a retrain. It does **not** require new labelling: `build_crop_cache` already projects each ground-truth 3D box to a 2D box, so KITTI supplies the training signal directly.

### D-00-4 — Detector choice is a licensing decision

torchvision `fasterrcnn_resnet50_fpn`, BSD-3. YOLO (Ultralytics) is faster and more accurate off the shelf but is **AGPL-3.0**, whose network-use copyleft would oblige source disclosure for a hosted service. Rejected on that basis, not on merit. Record this reasoning whenever the detector is discussed.

### D-00-5 — Output granularity

The model classifies a **whole tracklet**, so the product returns **one label per tracked object**, not one per frame. The annotated video applies that single label across the track's whole life. Do not design APIs or UI that imply per-frame classification.

---

## Constraints

### C-00-1 — The model will not generalise to arbitrary video

It was trained on **293 tracklets** from nine KITTI sequences: 235 Car, 30 Van, 12 Pedestrian, 9 Cyclist, 7 Truck. Daylight German road scenes, one camera, one mounting position.

This is a product constraint, not a caveat to bury:

- Scope the product to **road and dashcam footage**
- Surface confidence on every prediction
- Detect and flag out-of-domain input rather than returning confident nonsense
- State plainly that five classes is the entire vocabulary — a dog, a bus or a traffic light will be forced into one of five wrong answers or dropped at the detector

### C-00-2 — Five classes, fixed

Adding a class requires labelled tracklets and a retrain. It is a change request, not a configuration option.

### C-00-3 — Honest metrics

Current measured performance is 0.922 pooled accuracy, 0.847 ± 0.149 macro F1, on ground-truth boxes with a frozen backbone. **Accuracy on detector-supplied boxes is unmeasured and will be lower.** No document may quote the 0.922 figure as the application's expected accuracy.

### C-00-4 — Known unmeasured gaps

End-to-end fine-tuning smoke-tested only; no modality ablation; one seed per fold. Carry these forward into risk sections rather than quietly dropping them.

---

## Non-goals

- Real-time or streaming inference — the model is bidirectional and inherently offline
- 3D localisation, depth or distance estimation — there is no LiDAR at inference
- Classes beyond the five
- Re-identifying an object across separate videos
- Replacing the detector's own COCO classes with ours for non-road objects

---

## Open questions

- **OQ-00-1** Maximum accepted video length and resolution — drives cost, latency and the Project Plan. Needs a number before the Technical Specification is final.
- **OQ-00-2** Whether out-of-domain detection is a v1 feature or a documented limitation.
- **OQ-00-3** Whether annotated video output is required at v1 or JSON alone suffices.

---

## Where this came from

`docs/project/01-project-brief.md`, `02-business-requirements.md`, `03-product-requirements.md`, `04-scope-document.md`.
