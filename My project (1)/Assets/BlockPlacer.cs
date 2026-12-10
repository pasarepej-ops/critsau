using UnityEngine;

public class BlockPlacer : MonoBehaviour
{
    public GameObject[] blockPrefabs;
    public float placeDistance = 5f;
    private int selectedBlock = 0;

    void Update()
    {
        if (Input.GetKeyDown(KeyCode.Alpha1)) selectedBlock = 0;
        if (Input.GetKeyDown(KeyCode.Alpha2)) selectedBlock = 1;
        if (Input.GetKeyDown(KeyCode.Alpha3)) selectedBlock = 2;

        if (Input.GetMouseButtonDown(0))
        {
            PlaceBlock();
        }

        if (Input.GetMouseButtonDown(1))
        {
            BreakBlock();
        }
    }

    void PlaceBlock()
    {
        if (blockPrefabs.Length == 0) return;

        Ray ray = Camera.main.ScreenPointToRay(new Vector3(Screen.width / 2, Screen.height / 2));
        RaycastHit hit;

        if (Physics.Raycast(ray, out hit, placeDistance))
        {
            Vector3 placePos = hit.point + hit.normal * 0.5f;
            placePos = new Vector3(Mathf.Round(placePos.x), Mathf.Round(placePos.y), Mathf.Round(placePos.z));

            Instantiate(blockPrefabs[selectedBlock], placePos, Quaternion.identity);
        }
    }

    void BreakBlock()
    {
        Ray ray = Camera.main.ScreenPointToRay(new Vector3(Screen.width / 2, Screen.height / 2));
        RaycastHit hit;

        if (Physics.Raycast(ray, out hit, placeDistance))
        {
            if (hit.collider.gameObject.CompareTag("Block"))
            {
                Destroy(hit.collider.gameObject);
            }
        }
    }
    public int GetSelectedBlock()
    {
        return selectedBlock;
    }
}
