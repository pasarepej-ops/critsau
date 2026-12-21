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
        Cursor.lockState = CursorLockMode.Locked;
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
