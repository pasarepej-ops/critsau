using UnityEngine;

public class PlayerMovement : MonoBehaviour
{
    public float speed = 5f;
    public float mouseSensitivity = 2f;
    public float jumpForce = 5f;

    private CharacterController controller;
    private float xRotation = 0f;
    private Vector3 velocity;
    private bool isGrounded;
    private PlayerCamera playerCamera;

    public float LookPitch { get { return xRotation; } }

    void Start()
    {
        controller = GetComponent<CharacterController>();
        playerCamera = GetComponent<PlayerCamera>();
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
    }

    void Update()
    {
        isGrounded = controller.isGrounded;
        if (isGrounded && velocity.y < 0)
        {
            velocity.y = -2f;
        }

        // Поки відкритий інвентар — стоїмо і не крутимо камеру.
        if (!Inventory.IsOpen)
        {
            // Рух
            float x = Input.GetAxis("Horizontal");
            float z = Input.GetAxis("Vertical");

            Vector3 move = transform.right * x + transform.forward * z;
            controller.Move(move * speed * Time.deltaTime);

            // Стрибок
            if (Input.GetButtonDown("Jump") && isGrounded)
            {
                velocity.y = Mathf.Sqrt(jumpForce * -2f * Physics.gravity.y);
            }
        }

        // Гравітація
        velocity.y += Physics.gravity.y * Time.deltaTime;
        controller.Move(velocity * Time.deltaTime);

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
}
