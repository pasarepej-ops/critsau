using UnityEngine;

public class BlockPlacer : MonoBehaviour
{
    public const int SlotCount = 9;

    public GameObject[] blockPrefabs;
    public float placeDistance = 5f;
    private int selectedBlock = 0;
    private PlayerCamera playerCamera;

    void Update()
    {
        // Клавіші 1-9 (і цифри на нампаді). Alpha1..9 і Keypad1..9 йдуть підряд.
        bool pickedByKey = false;
        for (int i = 0; i < SlotCount; i++)
        {
            if (Input.GetKeyDown((KeyCode)((int)KeyCode.Alpha1 + i))
                || Input.GetKeyDown((KeyCode)((int)KeyCode.Keypad1 + i)))
            {
                selectedBlock = i;
                pickedByKey = true;
            }
        }

        if (Inventory.IsOpen) return;

        // Коліщатко: вгору — слот лівіше, вниз — правіше, з зацикленням.
        if (!pickedByKey)
        {
            float scroll = ReadScroll();
            if (scroll > 0.01f)
                StepSelection(-1);
            else if (scroll < -0.01f)
                StepSelection(1);
        }

        if (Input.GetMouseButtonDown(0))
        {
            PlaceBlock();
        }

        if (Input.GetMouseButtonDown(1))
        {
            BreakBlock();
        }
    }

    void StepSelection(int delta)
    {
        selectedBlock += delta;
        if (selectedBlock < 0)
            selectedBlock = SlotCount - 1;
        else if (selectedBlock >= SlotCount)
            selectedBlock = 0;
    }

    // Старий Input Manager. Якщо вісь мовчить — запасний mouseScrollDelta.
    float ReadScroll()
    {
        float scroll = Input.GetAxis("Mouse ScrollWheel");
        if (Mathf.Abs(scroll) < 0.01f)
            scroll = Input.mouseScrollDelta.y;
        return scroll;
    }

    void PlaceBlock()
    {
        GameObject prefab = GetSelectedPrefab();
        if (prefab == null) return;

        RaycastHit hit;
        if (!TryAimHit(out hit)) return;

        Vector3 placePos = hit.point + hit.normal * 0.5f;
        placePos = new Vector3(Mathf.Round(placePos.x), Mathf.Round(placePos.y), Mathf.Round(placePos.z));

        Instantiate(prefab, placePos, Quaternion.identity);

        if (Inventory.Instance != null)
            Inventory.Instance.ConsumeHotbar(selectedBlock, 1);
    }

    void BreakBlock()
    {
        RaycastHit hit;
        if (!TryAimHit(out hit)) return;

        if (hit.collider.gameObject.CompareTag("Block"))
        {
            GameObject broken = hit.collider.gameObject;
            Inventory inventory = Inventory.Instance;
            GameObject prefab = inventory != null ? inventory.FindPrefabForBlock(broken) : null;

            if (inventory != null && prefab != null && !inventory.CanAdd(prefab, 1))
                return;

            if (inventory != null && prefab != null)
                inventory.TryAdd(prefab, 1);

            Destroy(broken);
        }
    }

    // Промінь з очей гравця вздовж погляду, свої колайдери пропускаємо.
    bool TryAimHit(out RaycastHit best)
    {
        best = default(RaycastHit);

        Vector3 origin;
        Vector3 direction;
        if (!TryGetAim(out origin, out direction)) return false;

        RaycastHit[] hits = Physics.RaycastAll(origin, direction, placeDistance, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
        float bestDist = float.MaxValue;
        bool found = false;

        for (int i = 0; i < hits.Length; i++)
        {
            if (IsOwnCollider(hits[i].collider)) continue;
            if (hits[i].distance < bestDist)
            {
                bestDist = hits[i].distance;
                best = hits[i];
                found = true;
            }
        }

        return found;
    }

    bool TryGetAim(out Vector3 origin, out Vector3 direction)
    {
        if (playerCamera == null)
            playerCamera = GetComponent<PlayerCamera>();

        if (playerCamera != null)
        {
            origin = playerCamera.EyePosition;
            direction = playerCamera.AimDirection;
            return true;
        }

        Camera cam = Camera.main;
        if (cam == null)
        {
            origin = transform.position;
            direction = transform.forward;
            return false;
        }

        Ray ray = cam.ScreenPointToRay(new Vector3(Screen.width / 2, Screen.height / 2));
        origin = ray.origin;
        direction = ray.direction;
        return true;
    }

    bool IsOwnCollider(Collider col)
    {
        if (col == null) return false;
        Transform t = col.transform;
        return t == transform || t.IsChildOf(transform);
    }

    public int GetSelectedBlock()
    {
        return selectedBlock;
    }

    public GameObject GetPrefabForSlot(int index)
    {
        if (Inventory.Instance != null)
            return Inventory.Instance.GetHotbarPrefab(index);

        if (blockPrefabs == null) return null;
        if (index < 0 || index >= blockPrefabs.Length) return null;
        return blockPrefabs[index];
    }

    GameObject GetSelectedPrefab()
    {
        if (Inventory.Instance != null)
        {
            if (Inventory.Instance.GetHotbarCount(selectedBlock) <= 0) return null;
            return Inventory.Instance.GetHotbarPrefab(selectedBlock);
        }

        return GetPrefabForSlot(selectedBlock);
    }
}
