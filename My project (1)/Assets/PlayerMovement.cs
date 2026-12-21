using UnityEngine;

public class PlayerMovement : MonoBehaviour
{
    public float speed = 5f;
    public float mouseSensitivity = 2f;
    public float jumpForce = 5f;

    [Header("Minecraft-style crouch / sneak")]
    public float crouchSpeedMultiplier = 0.35f;
    public float crouchWorldHeight = 1.44f;
    public float crouchEyeDrop = 0.32f;
    public float crouchBlendSpeed = 14f;
    public float ledgeStepDown = 0.30f;
    public float ledgeEdgeInset = 0.06f;
    public float ceilingCheckRadiusScale = 0.86f;

    private CharacterController controller;
    private float xRotation = 0f;
    private Vector3 velocity;
    private bool isGrounded;
    private PlayerCamera playerCamera;
    private PlayerVisual playerVisual;

    private float standingWorldHeight = 1.84f;
    private float standingWorldSkin = 0.03f;
    private float standingWorldRadius = 0.30f;
    private float standingCenterY;
    private float standingBottom;
    private float appliedWorldHeight = 1.84f;
    private bool crouching;
    private float crouchBlend;
    private readonly Collider[] ceilingHits = new Collider[16];
    private readonly RaycastHit[] groundHits = new RaycastHit[12];
    private readonly RaycastHit[] ceilingCastHits = new RaycastHit[12];

    public float LookPitch { get { return xRotation; } }
    public bool IsCrouching { get { return crouching; } }
    public float CrouchBlend { get { return crouchBlend; } }
    public float CrouchEyeDropWorld { get { return crouchEyeDrop * crouchBlend; } }

    void Start()
    {
        controller = GetComponent<CharacterController>();
        playerCamera = GetComponent<PlayerCamera>();
        playerVisual = GetComponent<PlayerVisual>();
        FitDoorwayCollision();
        Cursor.lockState = CursorLockMode.Locked;
    }

    // Keep the capsule under a 2-block opening. Visual height is 1.84 world
    // blocks; the player transform is scaled to 0.8, so local height is 2.30.
    // CharacterController skinWidth inflates both the top and bottom, so the
    // collision span is worldHeight + 2 * worldSkin. Radius 0.30 matches a
    // 0.60-wide body so a 1-block doorway stays walkable.
    void FitDoorwayCollision()
    {
        if (controller == null) return;

        float scaleY = Mathf.Max(0.0001f, Mathf.Abs(transform.lossyScale.y));
        float scaleX = Mathf.Max(0.0001f, Mathf.Abs(transform.lossyScale.x));
        const float worldHeight = 1.84f;
        const float worldSkin = 0.03f;
        const float worldRadius = 0.30f;
        controller.height = worldHeight / scaleY;
        controller.radius = worldRadius / scaleX;
        controller.center = Vector3.zero;
        controller.skinWidth = worldSkin / scaleY;

        float minHeight = controller.radius * 2f;
        if (controller.height < minHeight)
            controller.height = minHeight;

        standingWorldHeight = worldHeight;
        standingWorldSkin = worldSkin;
        standingWorldRadius = worldRadius;
        standingCenterY = 0f;
        standingBottom = ColliderBottom(standingCenterY, standingWorldHeight, standingWorldSkin);
        appliedWorldHeight = standingWorldHeight;
    }

    void Update()
    {
        isGrounded = controller.isGrounded;
        if (isGrounded && velocity.y < 0)
        {
            velocity.y = -2f;
        }

        UpdateCrouchState();
        ApplyCrouchCollider();
        UpdateCrouchBlend();

        // Поки відкритий інвентар — стоїмо і не крутимо камеру.
        if (!Inventory.IsOpen)
        {
            // Рух
            float x = Input.GetAxis("Horizontal");
            float z = Input.GetAxis("Vertical");

            Vector3 move = transform.right * x + transform.forward * z;
            float currentSpeed = speed * (crouching ? crouchSpeedMultiplier : 1f);
            Vector3 displacement = move * currentSpeed * Time.deltaTime;
            displacement.y = 0f;

            if (crouching && isGrounded)
                displacement = ClampSneakToLedge(displacement);

            controller.Move(displacement);

            // Стрибок
            if (Input.GetButtonDown("Jump") && isGrounded)
            {
                velocity.y = Mathf.Sqrt(jumpForce * -2f * Physics.gravity.y);
            }
        }

        // Гравітація
        velocity.y += Physics.gravity.y * Time.deltaTime;
        controller.Move(velocity * Time.deltaTime);

        if (playerVisual == null)
            playerVisual = GetComponent<PlayerVisual>();
        if (playerVisual != null)
            playerVisual.SetCrouching(crouching);

        if (Inventory.IsOpen) return;

        // Камера мишкою: yaw на гравці, pitch зберігаємо для PlayerCamera.
        float mouseX = Input.GetAxis("Mouse X") * mouseSensitivity;
        float mouseY = Input.GetAxis("Mouse Y") * mouseSensitivity;

        xRotation -= mouseY;
        xRotation = Mathf.Clamp(xRotation, -80f, 80f);

        transform.Rotate(Vector3.up * mouseX);

        if (playerCamera == null)
            playerCamera = GetComponent<PlayerCamera>();

        // Якщо окремої камери немає — лишаємо старий first-person на дочірній камері.
        if (playerCamera == null && Camera.main != null)
            Camera.main.transform.localRotation = Quaternion.Euler(xRotation, 0f, 0f);
    }

    void UpdateCrouchState()
    {
        bool wantsCrouch = Input.GetKey(KeyCode.LeftShift) || Input.GetKey(KeyCode.RightShift);
        if (wantsCrouch)
        {
            crouching = true;
            return;
        }

        if (crouching && !HasStandingClearance())
        {
            crouching = true;
            return;
        }

        crouching = false;
    }

    void UpdateCrouchBlend()
    {
        float target = crouching ? 1f : 0f;
        float t = 1f - Mathf.Exp(-crouchBlendSpeed * Time.deltaTime);
        crouchBlend = Mathf.Lerp(crouchBlend, target, t);
        if (Mathf.Abs(crouchBlend - target) < 0.001f)
            crouchBlend = target;
    }

    void ApplyCrouchCollider()
    {
        if (controller == null) return;

        float targetHeight = crouching ? crouchWorldHeight : standingWorldHeight;
        if (Mathf.Abs(targetHeight - appliedWorldHeight) < 0.0001f
            && Mathf.Abs(controller.height * Mathf.Abs(transform.lossyScale.y) - targetHeight) < 0.0001f)
            return;

        float scaleY = Mathf.Max(0.0001f, Mathf.Abs(transform.lossyScale.y));
        float centerY = CenterYForHeight(targetHeight, standingBottom, standingWorldSkin);
        controller.height = targetHeight / scaleY;
        controller.center = new Vector3(0f, centerY / scaleY, 0f);

        float minHeight = controller.radius * 2f;
        if (controller.height < minHeight)
            controller.height = minHeight;

        appliedWorldHeight = targetHeight;
    }

    // Keep the capsule feet planted: bottom = center.y - height * 0.5f - skinWidth.
    public static float ColliderBottom(float centerY, float height, float skinWidth)
    {
        return centerY - height * 0.5f - skinWidth;
    }

    public static float CenterYForHeight(float height, float bottom, float skinWidth)
    {
        return bottom + height * 0.5f + skinWidth;
    }

    bool HasStandingClearance()
    {
        if (controller == null) return true;

        float crouchedTop = standingBottom + crouchWorldHeight + standingWorldSkin;
        float standingTop = standingBottom + standingWorldHeight + standingWorldSkin;
        float headroom = standingTop - crouchedTop;
        if (headroom <= 0.001f) return true;

        // Keep the probe inside the crouched-to-standing band so a legal 2-block
        // ceiling is not treated as a blockage.
        float radius = Mathf.Clamp(standingWorldRadius * ceilingCheckRadiusScale, 0.05f, headroom * 0.45f);
        float crouchedTopWorld = transform.position.y + crouchedTop;
        float standingTopWorld = transform.position.y + standingTop;

        Vector3 origin = transform.position;
        origin.y = crouchedTopWorld + radius;
        float castDistance = Mathf.Max(0.01f, headroom - 2f * radius);

        // SphereCast from the crouched top up through the standing headroom.
        int castCount = Physics.SphereCastNonAlloc(
            origin,
            radius,
            Vector3.up,
            ceilingCastHits,
            castDistance,
            Physics.DefaultRaycastLayers,
            QueryTriggerInteraction.Ignore);
        for (int i = 0; i < castCount; i++)
        {
            if (IsOwnCollider(ceilingCastHits[i].collider)) continue;
            return false;
        }

        // Occupancy check of the standing volume above the crouched top.
        // OverlapCapsule is the ignore-self equivalent of Physics.CheckCapsule.
        Vector3 capBottom = transform.position;
        capBottom.y = crouchedTopWorld + radius;
        Vector3 capTop = transform.position;
        capTop.y = standingTopWorld - radius;
        if (capTop.y < capBottom.y)
            capTop.y = capBottom.y;

        int overlap = Physics.OverlapCapsuleNonAlloc(
            capBottom,
            capTop,
            radius,
            ceilingHits,
            Physics.DefaultRaycastLayers,
            QueryTriggerInteraction.Ignore);
        for (int i = 0; i < overlap; i++)
        {
            if (IsOwnCollider(ceilingHits[i])) continue;
            return false;
        }

        return true;
    }

    Vector3 ClampSneakToLedge(Vector3 displacement)
    {
        Vector3 pos = transform.position;
        float dx = displacement.x;
        float dz = displacement.z;

        if (Mathf.Abs(dx) > 0.00001f && !HasGroundSupport(pos + new Vector3(dx, 0f, 0f)))
            dx = 0f;
        if (Mathf.Abs(dz) > 0.00001f && !HasGroundSupport(pos + new Vector3(dx, 0f, dz)))
            dz = 0f;

        return new Vector3(dx, 0f, dz);
    }

    bool HasGroundSupport(Vector3 worldPos)
    {
        float feetY = transform.position.y + standingBottom;
        float probeRadius = Mathf.Max(0.04f, standingWorldRadius - ledgeEdgeInset);
        float startY = feetY + 0.08f;
        float distance = 0.08f + ledgeStepDown;

        if (ProbeGround(worldPos.x, startY, worldPos.z, distance))
            return true;

        if (ProbeGround(worldPos.x + probeRadius, startY, worldPos.z, distance))
            return true;
        if (ProbeGround(worldPos.x - probeRadius, startY, worldPos.z, distance))
            return true;
        if (ProbeGround(worldPos.x, startY, worldPos.z + probeRadius, distance))
            return true;
        if (ProbeGround(worldPos.x, startY, worldPos.z - probeRadius, distance))
            return true;

        float diag = probeRadius * 0.70710678f;
        if (ProbeGround(worldPos.x + diag, startY, worldPos.z + diag, distance))
            return true;
        if (ProbeGround(worldPos.x + diag, startY, worldPos.z - diag, distance))
            return true;
        if (ProbeGround(worldPos.x - diag, startY, worldPos.z + diag, distance))
            return true;
        if (ProbeGround(worldPos.x - diag, startY, worldPos.z - diag, distance))
            return true;

        return false;
    }

    bool ProbeGround(float x, float y, float z, float distance)
    {
        int count = Physics.RaycastNonAlloc(
            new Vector3(x, y, z),
            Vector3.down,
            groundHits,
            distance,
            Physics.DefaultRaycastLayers,
            QueryTriggerInteraction.Ignore);

        for (int i = 0; i < count; i++)
        {
            Collider col = groundHits[i].collider;
            if (col == null) continue;
            if (IsOwnCollider(col)) continue;
            if (groundHits[i].normal.y < 0.35f) continue;
            return true;
        }

        return false;
    }

    bool IsOwnCollider(Collider col)
    {
        if (col == null) return true;
        if (col.isTrigger) return true;
        Transform t = col.transform;
        if (t == transform || t.IsChildOf(transform)) return true;
        if (col.gameObject.layer == 2) return true;
        return false;
    }
}
