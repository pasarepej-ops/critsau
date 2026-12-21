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
    public float eyeLocalY = 0.6f;
    public float thirdPersonDistance = 3.6f;
    public float thirdPersonHeight = 0.18f;
    public float collisionRadius = 0.18f;
    public float collisionSkin = 0.12f;
    public float followSmooth = 16f;

    public CameraMode Mode { get; private set; }
    public bool IsFirstPerson { get { return Mode == CameraMode.FirstPerson; } }

    Camera cam;
    PlayerMovement movement;
    bool detached;
    bool snapped;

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
        BindCamera();
    }

    void Start()
    {
        BindCamera();
        SnapToTarget();
    }

    void Update()
    {
        // F5 не чіпаємо, поки відкритий інвентар.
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
    }

    public Vector3 EyePosition
    {
        get { return transform.TransformPoint(new Vector3(0f, eyeLocalY, 0f)); }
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

        if (!smooth)
        {
            cam.transform.position = targetPos;
            cam.transform.rotation = targetRot;
            return;
        }

        float t = 1f - Mathf.Exp(-followSmooth * Time.deltaTime);
        cam.transform.position = Vector3.Lerp(cam.transform.position, targetPos, t);
        cam.transform.rotation = Quaternion.Slerp(cam.transform.rotation, targetRot, t);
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

    // Тягнемо камеру до очей, якщо між ними земля або поставлений блок.
    Vector3 ResolveCollision(Vector3 origin, Vector3 desired)
    {
        Vector3 delta = desired - origin;
        float dist = delta.magnitude;
        if (dist < 0.001f) return desired;

        Vector3 dir = delta / dist;
        float nearest = dist;
        bool blocked = false;

        RaycastHit[] sphereHits = Physics.SphereCastAll(origin, collisionRadius, dir, dist, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
        for (int i = 0; i < sphereHits.Length; i++)
        {
            if (IsOwnCollider(sphereHits[i].collider)) continue;
            if (sphereHits[i].distance < nearest)
            {
                nearest = sphereHits[i].distance;
                blocked = true;
            }
        }

        RaycastHit[] rayHits = Physics.RaycastAll(origin, dir, dist, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
        for (int i = 0; i < rayHits.Length; i++)
        {
            if (IsOwnCollider(rayHits[i].collider)) continue;
            if (rayHits[i].distance < nearest)
            {
                nearest = rayHits[i].distance;
                blocked = true;
            }
        }

        if (!blocked) return desired;

        float pulled = Mathf.Max(0.12f, nearest - collisionSkin);
        return origin + dir * pulled;
    }

    bool IsOwnCollider(Collider col)
    {
        if (col == null) return false;
        Transform t = col.transform;
        return t == transform || t.IsChildOf(transform);
    }
}
