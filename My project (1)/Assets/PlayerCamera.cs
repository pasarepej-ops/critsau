using UnityEngine;

[DefaultExecutionOrder(40)]
public class PlayerCamera : MonoBehaviour
{
    public enum CameraMode
    {
        FirstPerson = 0,
        ThirdPersonBack = 1,
        ThirdPersonFront = 2
    }

    public KeyCode toggleKey = KeyCode.F5;
    public float eyeLocalY = 0.60f;
    public float thirdPersonDistance = 3.6f;
    public float thirdPersonHeight = 0.18f;
    public float collisionRadius = 0.18f;
    public float collisionSkin = 0.12f;
    public float followSmooth = 16f;
    public float switchSmooth = 9f;
    public float collisionRecoverSmooth = 7f;
    public float thirdPersonNearClip = 0.08f;

    public CameraMode Mode { get; private set; }
    public bool IsFirstPerson { get { return Mode == CameraMode.FirstPerson; } }

    Camera cam;
    PlayerMovement movement;
    bool detached;
    bool snapped;
    bool switching;
    float switchTimer;
    float collisionDistance;
    float savedNearClip = 0.3f;
    bool nearClipSaved;
    readonly RaycastHit[] sphereHits = new RaycastHit[16];
    readonly RaycastHit[] rayHits = new RaycastHit[16];

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Bootstrap()
    {
        PlayerMovement player = FindFirstObjectByType<PlayerMovement>();
        if (player == null) return;
        if (player.GetComponent<PlayerCamera>() == null)
            player.gameObject.AddComponent<PlayerCamera>();
    }

    void Awake()
    {
        movement = GetComponent<PlayerMovement>();
        Mode = CameraMode.FirstPerson;
        collisionDistance = thirdPersonDistance;
        BindCamera();
    }

    void Start()
    {
        BindCamera();
        SnapToTarget();
    }

    void Update()
    {
        // F5 stays ignored while the inventory is open.
        if (Inventory.IsOpen) return;
        if (Input.GetKeyDown(toggleKey))
            CycleMode();
    }

    void LateUpdate()
    {
        BindCamera();
        if (cam == null) return;
        ApplyCamera(!snapped);
        snapped = true;
    }

    public void CycleMode()
    {
        int next = ((int)Mode + 1) % 3;
        Mode = (CameraMode)next;
        switching = true;
        switchTimer = 0.28f;
    }

    public Vector3 EyePosition
    {
        get
        {
            float dropLocal = 0f;
            if (movement == null)
                movement = GetComponent<PlayerMovement>();
            if (movement != null)
            {
                float scaleY = Mathf.Max(0.0001f, Mathf.Abs(transform.lossyScale.y));
                dropLocal = movement.CrouchEyeDropWorld / scaleY;
            }
            return transform.TransformPoint(new Vector3(0f, eyeLocalY - dropLocal, 0f));
        }
    }

    public Quaternion AimRotation
    {
        get
        {
            if (movement == null)
                movement = GetComponent<PlayerMovement>();
            float pitch = movement != null ? movement.LookPitch : 0f;
            return Quaternion.Euler(pitch, transform.eulerAngles.y, 0f);
        }
    }

    public Vector3 AimDirection
    {
        get { return AimRotation * Vector3.forward; }
    }

    void BindCamera()
    {
        if (cam == null)
            cam = Camera.main;
        if (cam == null) return;

        if (!nearClipSaved)
        {
            savedNearClip = cam.nearClipPlane;
            nearClipSaved = true;
        }

        if (!detached && cam.transform.parent == transform)
        {
            cam.transform.SetParent(null, true);
            cam.transform.localScale = Vector3.one;
            detached = true;
        }
        else if (cam.transform.parent != transform)
        {
            detached = true;
            if (cam.transform.localScale != Vector3.one)
                cam.transform.localScale = Vector3.one;
        }
    }

    void SnapToTarget()
    {
        ApplyCamera(false);
        snapped = true;
    }

    void ApplyCamera(bool smooth)
    {
        Vector3 targetPos;
        Quaternion targetRot;
        GetDesiredPose(out targetPos, out targetRot);

        if (!IsFirstPerson)
            targetPos = ResolveCollision(EyePosition, targetPos);

        ApplyNearClip();

        if (!smooth)
        {
            cam.transform.position = targetPos;
            cam.transform.rotation = targetRot;
            switching = false;
            return;
        }

        if (switchTimer > 0f)
            switchTimer -= Time.deltaTime;
        else
            switching = false;

        // First person stays locked to mouse look unless a mode switch is blending.
        if (IsFirstPerson && !switching)
        {
            cam.transform.position = targetPos;
            cam.transform.rotation = targetRot;
            return;
        }

        float posSmooth = switching ? switchSmooth : followSmooth;
        float rotSmooth = switching ? switchSmooth : 28f;
        float pt = 1f - Mathf.Exp(-posSmooth * Time.deltaTime);
        float rt = 1f - Mathf.Exp(-rotSmooth * Time.deltaTime);

        cam.transform.position = Vector3.Lerp(cam.transform.position, targetPos, pt);
        // Keep look responsive: third-person rotation tracks aim immediately unless a mode switch is blending.
        if (switching)
            cam.transform.rotation = Quaternion.Slerp(cam.transform.rotation, targetRot, rt);
        else
            cam.transform.rotation = targetRot;
    }

    void ApplyNearClip()
    {
        if (cam == null) return;
        cam.nearClipPlane = IsFirstPerson ? savedNearClip : Mathf.Min(savedNearClip, thirdPersonNearClip);
    }

    void GetDesiredPose(out Vector3 position, out Quaternion rotation)
    {
        Quaternion aim = AimRotation;
        Vector3 eye = EyePosition;

        if (Mode == CameraMode.FirstPerson)
        {
            position = eye;
            rotation = aim;
            return;
        }

        Vector3 offset = new Vector3(0f, thirdPersonHeight, Mode == CameraMode.ThirdPersonBack ? -thirdPersonDistance : thirdPersonDistance);
        position = eye + aim * offset;

        if (Mode == CameraMode.ThirdPersonBack)
            rotation = aim;
        else
        {
            float pitch = movement != null ? movement.LookPitch : 0f;
            rotation = Quaternion.Euler(-pitch, transform.eulerAngles.y + 180f, 0f);
        }
    }

    // SphereCast from the head pivot to the desired third-person camera, then ease the pullback.
    Vector3 ResolveCollision(Vector3 origin, Vector3 desired)
    {
        Vector3 delta = desired - origin;
        float dist = delta.magnitude;
        if (dist < 0.001f) return desired;

        Vector3 dir = delta / dist;
        float nearest = dist;
        bool blocked = false;

        int sphereCount = Physics.SphereCastNonAlloc(origin, collisionRadius, dir, sphereHits, dist, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
        for (int i = 0; i < sphereCount; i++)
        {
            if (IsOwnCollider(sphereHits[i].collider)) continue;
            if (sphereHits[i].distance < nearest)
            {
                nearest = sphereHits[i].distance;
                blocked = true;
            }
        }

        int rayCount = Physics.RaycastNonAlloc(origin, dir, rayHits, dist, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
        for (int i = 0; i < rayCount; i++)
        {
            if (IsOwnCollider(rayHits[i].collider)) continue;
            if (rayHits[i].distance < nearest)
            {
                nearest = rayHits[i].distance;
                blocked = true;
            }
        }

        float targetDist = dist;
        if (blocked)
            targetDist = Mathf.Max(0.12f, nearest - collisionSkin);

        if (collisionDistance <= 0.001f)
            collisionDistance = targetDist;

        // Pull in immediately so the camera never clips, then ease back out.
        if (targetDist < collisionDistance)
            collisionDistance = targetDist;
        else
        {
            float t = 1f - Mathf.Exp(-collisionRecoverSmooth * Time.deltaTime);
            collisionDistance = Mathf.Lerp(collisionDistance, targetDist, t);
        }

        collisionDistance = Mathf.Clamp(collisionDistance, 0.12f, dist);
        return origin + dir * collisionDistance;
    }

    bool IsOwnCollider(Collider col)
    {
        if (col == null) return false;
        Transform t = col.transform;
        if (t == transform || t.IsChildOf(transform)) return true;
        if (col.gameObject.layer == 2) return true;
        return false;
    }
}
